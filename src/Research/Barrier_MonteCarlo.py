"""Monte Carlo study: discrete versus continuous GBM barrier monitoring.

Run: uv run python src/Research/Barrier_MonteCarlo.py
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Risk"))
from Brownian_Bridge import crossing_probability


def _validate(spot, barrier, volatility, horizon, n_paths, max_steps,
              observation_steps, direction):
    vals = (spot, barrier, volatility, horizon)
    if not all(np.isfinite(v) for v in vals):
        raise ValueError("Non-finite model parameter")
    if spot <= 0 or barrier <= 0 or volatility <= 0 or horizon <= 0:
        raise ValueError("Spot, barrier, volatility and horizon must be positive")
    if direction not in ("down", "up"):
        raise ValueError("direction must be down or up")
    if not isinstance(n_paths, int) or n_paths < 2:
        raise ValueError("n_paths must be an integer >= 2")
    if not isinstance(max_steps, int) or max_steps < 1:
        raise ValueError("max_steps must be a positive integer")
    if not observation_steps or any(
        not isinstance(n, int) or n < 1 or max_steps % n
        for n in observation_steps
    ):
        raise ValueError("Each observation frequency must divide max_steps")


def _summary(samples):
    samples = np.asarray(samples, dtype=float)
    mean = float(samples.mean())
    se = float(samples.std(ddof=1) / np.sqrt(samples.size))
    return mean, se, (mean - 1.96 * se, mean + 1.96 * se)


def compare_barrier_monitoring(
    spot=100.0, barrier=95.0, volatility=0.35,
    drift=0.03, horizon=1 / 12, n_paths=20000,
    max_steps=96, observation_steps=(1, 4, 24, 96),
    direction="down", seed=42,
):
    """Paired MC using the same finest-grid GBM paths for all frequencies.

    Brownian bridge output is a conditional probability (Rao-Blackwell
    estimator), not a sampled KO event. Confidence intervals are normal
    approximations to Monte Carlo sampling uncertainty.
    """
    observation_steps = tuple(observation_steps)
    _validate(spot, barrier, volatility, horizon, n_paths, max_steps,
              observation_steps, direction)
    if not np.isfinite(drift):
        raise ValueError("drift must be finite")

    rng = np.random.default_rng(seed)
    dt = horizon / max_steps
    increments = ((drift - 0.5 * volatility**2) * dt
                  + volatility * np.sqrt(dt)
                  * rng.standard_normal((n_paths, max_steps)))
    log_paths = np.concatenate(
        [np.full((n_paths, 1), np.log(spot)),
         np.log(spot) + np.cumsum(increments, axis=1)],
        axis=1,
    )
    paths = np.exp(log_paths)
    results = []

    for n_steps in observation_steps:
        stride = max_steps // n_steps
        sampled = paths[:, ::stride]
        if direction == "down":
            discrete = (sampled <= barrier).any(axis=1).astype(float)
        else:
            discrete = (sampled >= barrier).any(axis=1).astype(float)

        interval_dt = horizon / n_steps
        survival = np.ones(n_paths)
        for i in range(n_steps):
            s0, s1 = sampled[:, i], sampled[:, i + 1]
            if direction == "down":
                touched = (s0 <= barrier) | (s1 <= barrier)
                a = np.log(np.maximum(s0, barrier) / barrier)
                b = np.log(np.maximum(s1, barrier) / barrier)
            else:
                touched = (s0 >= barrier) | (s1 >= barrier)
                a = np.log(barrier / np.minimum(s0, barrier))
                b = np.log(barrier / np.minimum(s1, barrier))
            p = np.where(touched, 1.0,
                         np.exp(-2 * a * b / (volatility**2 * interval_dt)))
            survival *= 1.0 - p

        bridge = 1.0 - survival
        difference = bridge - discrete
        discrete_mean, discrete_se, discrete_ci = _summary(discrete)
        bridge_mean, bridge_se, bridge_ci = _summary(bridge)
        bias_mean, bias_se, bias_ci = _summary(difference)
        results.append({
            "steps": n_steps,
            "discrete": discrete_mean,
            "discrete_ci95": discrete_ci,
            "bridge": bridge_mean,
            "bridge_ci95": bridge_ci,
            "missed_probability": bias_mean,
            "missed_ci95": bias_ci,
            "discrete_se": discrete_se,
            "bridge_se": bridge_se,
            "missed_se": bias_se,
        })
    return results


def main():
    rows = compare_barrier_monitoring()
    print("\n" + "=" * 90)
    print("ETP RESEARCH | MONTE CARLO BARRIER MONITORING".center(90))
    print("=" * 90)
    print("GBM | S0=100 | Down barrier=95 | sigma=35% | T=1 month | 20,000 paths")
    print("Bridge = conditional continuous-monitoring probability; not observed hits")
    print("-" * 90)
    print(f"{'Steps':>7} {'Discrete KO':>15} {'Bridge KO':>15} {'Missed (pp)':>15} {'95% CI missed (pp)':>25}")
    for r in rows:
        lo, hi = r["missed_ci95"]
        print(f"{r['steps']:>7d} {r['discrete']:>14.2%} {r['bridge']:>14.2%} "
              f"{100*r['missed_probability']:>14.2f} "
              f"[{100*lo:.2f}, {100*hi:.2f}]".rjust(25))
    print("=" * 90)
    print("CIs quantify sampling uncertainty, not GBM model uncertainty.\n")


if __name__ == "__main__":
    main()
