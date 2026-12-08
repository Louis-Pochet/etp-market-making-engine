"""Adversarial approval and risk-off integration regression tests."""
from copy import deepcopy
import pytest
from src.Desk.Execution_Comparison import make_desk,synthetic_market
from src.Desk.Trading_Desk import theoretical_price
from src.Research import Client_Flow_MonteCarlo as sim


def test_coherent_but_over_limit_hedge_is_rejected_atomically():
    d=make_desk()
    fair=theoretical_price(d.instruments[d.client])
    d.client_trade("SELL",1000,fair)
    d.risk_limits=(25.,2.,40.)
    proposal={"revision":d.revision,
              "trades":((d.options[0],0),(d.options[1],0),(d.stock,0)),
              "after":d.risk(),"limits":(25.,2.,40.)}
    before=d.snapshot()
    with pytest.raises(ValueError,match="risk limits"):
        d.approve_hedge(proposal)
    assert d.snapshot()==before
    with pytest.raises(ValueError,match="risk limits"):
        d.approve_hedge_with_market(proposal,synthetic_market(d))
    assert d.snapshot()==before


def test_risk_off_prevents_new_client_fill_and_preserves_existing_book(monkeypatch):
    d=make_desk()
    fair=theoretical_price(d.instruments[d.client])
    d.client_trade("SELL",1000,fair)
    opening=deepcopy(d)
    monkeypatch.setattr(sim,"make_desk",lambda:deepcopy(opening))
    r=sim.simulate((sim.Request(125.,"BUY",250,.055),),
                   partial_fills=True,auto_rehedge=True,
                   hedge_depth=0,max_client_inventory=1000)
    row=r["rows"][0]
    assert row["risk_off"] is True
    assert row["status"]=="RISK_OFF"
    assert row["filled"]==0
    assert r["risk_off_events"]==1
    assert r["rehedge_blocked"]==1
    assert r["final"]["positions"]==opening.positions
    assert r["pnl"]==pytest.approx(r["spot_pnl"]+r["theta_pnl"]+
                    r["funding_pnl"]+r["client_edge"]-r["hedge_drag"])
