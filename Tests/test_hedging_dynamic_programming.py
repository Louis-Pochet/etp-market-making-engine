import numpy as np
import pytest

from src.Risk.Hedging_Dynamic_Programming import solve_hedging_dp


@pytest.fixture(scope="module")
def baseline():
    return solve_hedging_dp(
        horizon=10,
        max_delta=30,
        flow_size=5,
        flow_probability=0.4,
        risk_aversion=0.01,
        fixed_cost=0.25,
    )


def test_policy_symmetry(baseline):
    states, values, policy = baseline

    for delta in range(1, 21):
        i_pos = int(np.where(states == delta)[0][0])
        i_neg = int(np.where(states == -delta)[0][0])

        assert policy[0, i_pos] == -policy[0, i_neg]
        assert values[0, i_pos] == pytest.approx(
            values[0, i_neg]
        )


def test_no_trade_region(baseline):
    states, _, policy = baseline

    for delta in [-2, -1, 0, 1, 2]:
        index = int(np.where(states == delta)[0][0])
        assert policy[0, index] == 0


def test_fixed_cost_zero():
    states, _, policy = solve_hedging_dp(
        horizon=1,
        max_delta=20,
        flow_size=5,
        fixed_cost=0.0,
        risk_aversion=0.1,
    )

    index = int(np.where(states == 10)[0][0])

    assert policy[0, index] == -10


def test_terminal_period_matches_one_step_grid():
    max_delta = 20
    spot = 100.0
    volatility = 0.25
    risk_aversion = 0.01
    cost_bps = 5.0
    fixed_cost = 0.25
    dt = 1 / 252

    states, values, policy = solve_hedging_dp(
        horizon=3,
        max_delta=max_delta,
        flow_size=5,
        spot=spot,
        volatility=volatility,
        risk_aversion=risk_aversion,
        cost_bps=cost_bps,
        fixed_cost=fixed_cost,
        dt=dt,
    )

    a = risk_aversion * volatility**2 * spot**2 * dt
    b = cost_bps * spot / 10000

    for delta in [-10, -5, 0, 5, 10]:
        costs = []

        for residual in states:
            trade = residual - delta

            cost = (
                b * abs(trade)
                + (fixed_cost if trade != 0 else 0)
                + 0.5 * a * residual**2
            )

            costs.append(cost)

        expected_cost = min(costs)
        index = int(delta + max_delta)

        assert values[-2, index] == pytest.approx(
            expected_cost
        )

        chosen_trade = policy[-1, index]
        chosen_residual = delta + chosen_trade

        chosen_cost = (
            b * abs(chosen_trade)
            + (fixed_cost if chosen_trade != 0 else 0)
            + 0.5 * a * chosen_residual**2
        )

        assert chosen_cost == pytest.approx(expected_cost)
