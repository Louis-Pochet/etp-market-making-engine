"""Accounting invariants across bookings, hedge preflight and market marks."""
from copy import deepcopy
from math import exp
import pytest

from src.Desk.Execution_Comparison import make_desk, synthetic_market
from src.Desk.Execution_Liquidity import Liquidity
from src.Desk.Trading_Desk import theoretical_price
from src.Desk.Time_Funding_Session import advance
from src.Desk.Partial_Client_Execution import execute_partial
from src.Desk.Constrained_Hedge_Optimizer import optimize


def test_signed_client_cash_and_mark_to_market_round_trip():
    desk=make_desk()
    fair=theoretical_price(desk.instruments[desk.client])
    desk.client_trade("BUY",250,fair+.02)
    first=desk.snapshot()
    assert first["positions"][desk.client]==-250
    assert first["cash"]==pytest.approx(250*(fair+.02))
    assert first["pnl"]==pytest.approx(5.)
    desk.client_trade("SELL",250,fair-.01)
    end=desk.snapshot()
    assert end["positions"][desk.client]==0
    assert end["cash"]==pytest.approx(250*.03)
    assert end["mtm"]==pytest.approx(0.)
    assert end["pnl"]==pytest.approx(7.5)
    assert end["fills"]==2


def test_market_hedge_execution_cost_equals_immediate_pnl_drag():
    desk=make_desk()
    fair=theoretical_price(desk.instruments[desk.client])
    desk.client_trade("BUY",1000,fair+.02)
    market=synthetic_market(desk)
    result=optimize(desk,market=market)
    assert result["status"]=="approved_candidate"
    before=desk.snapshot()
    fills_before=len(desk.blotter)
    after=desk.approve_hedge_with_market(result["proposal"],market)
    new_fills=desk.blotter[fills_before:]
    expected_drag=sum(
        fill.quantity*(fill.price-theoretical_price(desk.instruments[fill.symbol]))
        +fill.fee for fill in new_fills
    )
    assert after["pnl"]-before["pnl"]==pytest.approx(-expected_drag,abs=1e-8)
    assert after["fees"]-before["fees"]==pytest.approx(
        sum(fill.fee for fill in new_fills))
    assert after["cash"]+after["mtm"]==pytest.approx(after["pnl"])


def test_one_missing_liquidity_leg_rejects_all_hedge_fills():
    desk=make_desk()
    fair=theoretical_price(desk.instruments[desk.client])
    desk.client_trade("BUY",1000,fair+.02)
    result=optimize(desk,market=synthetic_market(desk))
    assert result["status"]=="approved_candidate"
    proposal=result["proposal"]
    active=[(sym,qty) for sym,qty in proposal["trades"] if qty]
    assert active
    market=synthetic_market(desk)
    sym,qty=active[-1]
    q=market[sym]
    market[sym]=Liquidity(q.bid,q.ask,0,0,q.impact_bps_per_unit)
    before=deepcopy(desk.snapshot())
    blotter=tuple(desk.blotter)
    with pytest.raises(ValueError,match="liquidity"):
        desk.approve_hedge_with_market(proposal,market)
    assert desk.snapshot()==before
    assert tuple(desk.blotter)==blotter


def test_partial_rejection_does_not_mutate_book_or_blotter():
    desk=make_desk()
    desk.max_client_inventory=0
    before=deepcopy(desk.snapshot())
    result=execute_partial(desk,"BUY",500,1.0)
    assert result["status"]=="REJECTED"
    assert result["filled"]==0
    assert desk.snapshot()==before
    assert desk.blotter==[]


def test_funding_accrual_and_spot_theta_reconcile():
    desk=make_desk()
    fair=theoretical_price(desk.instruments[desk.client])
    desk.client_trade("BUY",250,fair+.02)
    prior=desk.snapshot()
    dt=1/252
    change=advance(desk,103.,dt,borrow_rate=.06,lend_rate=.02)
    expected=prior["cash"]*(exp(.02*dt)-1)
    assert change["interest"]==pytest.approx(expected)
    assert change["pnl_change"]==pytest.approx(
        change["interest"]+change["spot_pnl"]+change["theta_pnl"])
    assert change["after"]["pnl"]==pytest.approx(
        change["after"]["cash"]+change["after"]["mtm"])


def test_invalid_expiry_advance_is_atomic():
    desk=make_desk()
    fair=theoretical_price(desk.instruments[desk.client])
    desk.client_trade("SELL",250,fair)
    before=deepcopy(desk.snapshot())
    instruments=dict(desk.instruments)
    with pytest.raises(ValueError,match="Expiry"):
        advance(desk,105.,.25)
    assert desk.snapshot()==before
    assert desk.instruments==instruments
