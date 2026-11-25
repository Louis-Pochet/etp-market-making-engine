
import numpy as np


def client_order_probabilities(
    fair_value,
    bid,
    ask,
    market_return=0.0,
    price_sensitivity=100.0,
    max_execution_probability=0.8,
    momentum_sensitivity=2.0,
):
    """
    Compute BUY, SELL and NONE probabilities.

    BUY: customer buys at the market maker's ask.
    SELL: customer sells at the market maker's bid.
    """

    if fair_value <= 0:
        return {"BUY": 0.0, "SELL": 0.0, "NONE": 1.0}

    if bid < 0 or ask < bid:
        raise ValueError("Invalid bid/ask quote.")

    if price_sensitivity < 0:
        raise ValueError("Price sensitivity must be non-negative.")

    if not 0 <= max_execution_probability <= 1:
        raise ValueError("Invalid maximum execution probability.")

    relative_ask = (ask - fair_value) / fair_value
    relative_bid = (fair_value - bid) / fair_value

    buy_argument = np.clip(
        price_sensitivity * relative_ask
        - momentum_sensitivity * market_return,
        -700.0,
        700.0,
    )

    sell_argument = np.clip(
        price_sensitivity * relative_bid
        + momentum_sensitivity * market_return,
        -700.0,
        700.0,
    )

    buy_intensity = 1.0 / (1.0 + np.exp(buy_argument))
    sell_intensity = 1.0 / (1.0 + np.exp(sell_argument))

    total_intensity = buy_intensity + sell_intensity

    if total_intensity == 0:
        return {"BUY": 0.0, "SELL": 0.0, "NONE": 1.0}

    # Overall execution probability decreases when
    # both sides of the quote become less attractive.
    execution_probability = (
        max_execution_probability
        * min(1.0, total_intensity)
    )

    p_buy = (
        execution_probability
        * buy_intensity
        / total_intensity
    )

    p_sell = (
        execution_probability
        * sell_intensity
        / total_intensity
    )

    return {
        "BUY": float(p_buy),
        "SELL": float(p_sell),
        "NONE": float(1.0 - execution_probability),
    }
