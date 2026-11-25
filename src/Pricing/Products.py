"""Simplified pricing models for leveraged ETPs."""


def turbo_long(
    spot,
    financing_level,
    barrier,
    ratio=1.0,
    knocked_out=False,
):
    """
    Simplified Turbo Long intrinsic-value model.

    Assumptions:
    - Same currency for spot and financing level.
    - No FX conversion or fees.
    - Zero residual value after knock-out.
    - Knock-out history supplied externally.
    """
    if spot < 0 or financing_level < 0:
        raise ValueError("Spot and financing level must be non-negative.")

    if ratio <= 0:
        raise ValueError("Ratio must be positive.")

    if barrier < 0:
        raise ValueError("Barrier must be non-negative.")

    if knocked_out or spot <= barrier:
        return 0.0

    return max(spot - financing_level, 0.0) / ratio


def mini_future_long(
    spot,
    financing_level,
    stop_loss,
    ratio=1.0,
    stopped_out=False,
    liquidation_price=None,
):
    """
    Simplified Mini-Future Long pricing.

    Before stop-loss: intrinsic value.
    After stop-loss: residual settlement value,
    if a liquidation price is provided.
    """
    if spot < 0 or financing_level < 0:
        raise ValueError("Spot and financing level must be non-negative.")

    if ratio <= 0:
        raise ValueError("Ratio must be positive.")

    if stop_loss < 0:
        raise ValueError("Stop-loss must be non-negative.")

    if liquidation_price is not None and liquidation_price < 0:
        raise ValueError("Liquidation price must be non-negative.")

    if stopped_out or spot <= stop_loss:
        if liquidation_price is None:
            return 0.0

        return max(
            liquidation_price - financing_level, 0.0
        ) / ratio

    return max(spot - financing_level, 0.0) / ratio

if __name__ == "__main__":
    spot = 100.0
    financing = 90.0
    ratio = 10.0

    turbo_price = turbo_long(
        spot=spot,
        financing_level=financing,
        barrier=90.0,
        ratio=ratio,
    )

    mini_price = mini_future_long(
        spot=spot,
        financing_level=financing,
        stop_loss=95.0,
        ratio=ratio,
    )

    print("\n===== ETP PRICING =====")
    print(f"Spot             : {spot:.2f}")
    print(f"Financing Level  : {financing:.2f}")
    print(f"Ratio            : {ratio:.2f}")
    print(f"Turbo Long       : {turbo_price:.4f}")
    print(f"Mini-Future Long : {mini_price:.4f}")


def turbo_short(
    spot,
    financing_level,
    barrier,
    ratio=1.0,
    knocked_out=False,
):
    """
    Simplified Turbo Short intrinsic-value model.

    The upper barrier triggers knock-out when spot >= barrier.
    Zero residual settlement after knock-out.
    """
    if spot < 0 or financing_level < 0 or barrier < 0:
        raise ValueError("Prices and barrier must be non-negative.")

    if ratio <= 0:
        raise ValueError("Ratio must be positive.")

    if knocked_out or spot >= barrier:
        return 0.0

    return max(financing_level - spot, 0.0) / ratio


def mini_future_short(
    spot,
    financing_level,
    stop_loss,
    ratio=1.0,
    stopped_out=False,
    liquidation_price=None,
):
    """
    Simplified Mini-Future Short pricing.

    Before stop-loss: intrinsic value.
    After stop-loss: residual settlement based on liquidation price.
    """
    if spot < 0 or financing_level < 0 or stop_loss < 0:
        raise ValueError("Prices and stop-loss must be non-negative.")

    if ratio <= 0:
        raise ValueError("Ratio must be positive.")

    if liquidation_price is not None and liquidation_price < 0:
        raise ValueError("Liquidation price must be non-negative.")

    if stopped_out or spot >= stop_loss:
        if liquidation_price is None:
            return 0.0

        return max(
            financing_level - liquidation_price, 0.0
        ) / ratio

    return max(financing_level - spot, 0.0) / ratio


def discount_certificate(
    spot,
    cap,
    maturity,
    rate,
    volatility,
    dividend_yield=0.0,
):
    """
    European Discount Certificate.

    Payoff at maturity: min(S_T, cap).

    Replication:
        Prepaid forward on the underlying
        minus a European call with strike = cap.

    Assumptions:
    - European maturity.
    - Continuous dividend yield.
    - Black-Scholes-Merton framework.
    - No issuer credit risk or fees.
    """
    import numpy as np
    try:
        from .Black_Scholes import black_scholes, black_scholes_greeks
    except ImportError:
        from Black_Scholes import black_scholes, black_scholes_greeks

    if spot <= 0 or cap <= 0:
        raise ValueError("Spot and cap must be positive.")
    if maturity < 0 or volatility < 0:
        raise ValueError("Maturity and volatility must be non-negative.")

    if maturity == 0:
        return {
            "price": float(min(spot, cap)),
            "delta": float(1.0 if spot < cap else 0.0),
        }

    call_price = black_scholes(
        spot, cap, maturity, rate,
        volatility, option_type="call", q=dividend_yield
    )

    prepaid_forward = spot * np.exp(-dividend_yield * maturity)
    price = prepaid_forward - call_price

    if volatility == 0:
        forward = spot * np.exp((rate - dividend_yield) * maturity)
        delta = (
            np.exp(-dividend_yield * maturity)
            if forward < cap else 0.0
        )
    else:
        call_greeks = black_scholes_greeks(
            spot, cap, maturity, rate,
            volatility, option_type="call", q=dividend_yield
        )
        delta = (
            np.exp(-dividend_yield * maturity)
            - call_greeks["delta"]
        )

    return {
        "price": float(price),
        "delta": float(delta),
    }


def financing_level_after_days(financing_level, annual_rate, elapsed_days, day_count=365):
    """Financing accrual with continuous compounding (simplified convention)."""
    import math

    values = (financing_level, annual_rate, elapsed_days, day_count)
    if not all(math.isfinite(x) for x in values):
        raise ValueError("Inputs must be finite.")
    if financing_level < 0 or elapsed_days < 0 or day_count <= 0:
        raise ValueError("Invalid financing parameters.")

    result = financing_level * math.exp(annual_rate * elapsed_days / day_count)
    if not math.isfinite(result):
        raise ValueError("Financing level overflow.")
    return result


def barrier_hit(spot_path, barrier, direction):
    """Check barrier touches at observed timestamps."""
    import math

    if direction not in ("long", "short"):
        raise ValueError("Invalid direction.")
    if not math.isfinite(barrier) or barrier < 0:
        raise ValueError("Invalid barrier.")

    prices = list(spot_path)
    if not prices or any(not math.isfinite(p) or p < 0 for p in prices):
        raise ValueError("Invalid spot path.")

    if direction == "long":
        return any(p <= barrier for p in prices)
    return any(p >= barrier for p in prices)


def price_turbo_from_path(
    spot_path, financing_level, barrier, direction,
    ratio=1.0, annual_financing_rate=0.0,
    elapsed_days=0.0, day_count=365
):
    """Simplified path-dependent Turbo valuation, with zero KO residual."""
    prices = list(spot_path)
    knocked_out = barrier_hit(prices, barrier, direction)

    financing_now = financing_level_after_days(
        financing_level, annual_financing_rate, elapsed_days, day_count
    )

    if direction == "long":
        price = turbo_long(prices[-1], financing_now, barrier, ratio, knocked_out)
    else:
        price = turbo_short(prices[-1], financing_now, barrier, ratio, knocked_out)

    return {
        "price": price,
        "knocked_out": knocked_out,
        "financing_level": financing_now,
    }


def price_mini_future_from_path(
    spot_path,
    financing_level,
    stop_loss,
    direction,
    ratio=1.0,
    liquidation_price=None,
):
    """
    Simplified Mini-Future lifecycle valuation.

    ACTIVE: intrinsic value.
    STOPPED: stop-loss triggered, settlement not yet known.
    SETTLED: residual value determined from liquidation price.

    Barriers are checked at observed timestamps only.
    Financing level is assumed fixed over the supplied path.
    """
    import math

    if direction not in ("long", "short"):
        raise ValueError("Direction must be 'long' or 'short'.")

    prices = list(spot_path)

    if not prices:
        raise ValueError("Spot path cannot be empty.")

    values = prices + [financing_level, stop_loss, ratio]
    if liquidation_price is not None:
        values.append(liquidation_price)

    if any(not math.isfinite(x) for x in values):
        raise ValueError("All numeric inputs must be finite.")

    if any(x < 0 for x in prices):
        raise ValueError("Spot prices must be non-negative.")

    if financing_level < 0 or stop_loss < 0 or ratio <= 0:
        raise ValueError("Invalid product parameters.")

    if liquidation_price is not None and liquidation_price < 0:
        raise ValueError("Liquidation price must be non-negative.")

    if direction == "long":
        hit_indices = [
            i for i, spot in enumerate(prices)
            if spot <= stop_loss
        ]
        pricer = mini_future_long
    else:
        hit_indices = [
            i for i, spot in enumerate(prices)
            if spot >= stop_loss
        ]
        pricer = mini_future_short

    first_hit = hit_indices[0] if hit_indices else None

    if first_hit is None:
        if liquidation_price is not None:
            raise ValueError("Cannot settle an active product.")

        price = pricer(
            prices[-1], financing_level, stop_loss, ratio
        )
        status = "ACTIVE"

    elif liquidation_price is None:
        price = None
        status = "STOPPED"

    else:
        price = pricer(
            prices[-1],
            financing_level,
            stop_loss,
            ratio,
            stopped_out=True,
            liquidation_price=liquidation_price,
        )
        status = "SETTLED"

    return {
        "status": status,
        "price": price,
        "first_stop_index": first_hit,
        "liquidation_price": liquidation_price,
    }
