import json
from pathlib import Path
import pytest
from test_bridge import host,call
import carvelink as c

def layout():
    job=call("design_cabinet",kind="upper",options={"doors":"overlay"})
    return [{"cabinet_id":job["id"],"x":i*24,"y":54} for i in range(2)]

def test_rollup(host):
    positions=layout()
    stock=call("stock_inventory",add=[dict(width=32,height=40,thickness=.75,material="Plywood",quantity=1,remnant=True)])
    assert len(stock["items"])==1
    result=call("plan_kitchen",placements=positions,price_per_sheet=60,back_sheet_price=30,hardware_prices={"hinges":5},labor_hours=3,hourly_rate=40)
    assert result["hardware"]["hinges"]==8 and result["hardware"]["shelf pins"]==16
    assert result["costs"]["labor"]==120 and result["costs"]["hardware"]==40
    assert result["costs"]["total"]==160+result["costs"]["material"]
    assert result["parts"]==18
    assert all(Path(result[k]).is_file() for k in ["labels","assembly","shopping","report","layout"])
    assert Path(result["labels"]).read_text().count("<svg")==18
    assert Path(result["labels"]).read_text().count("<svg viewBox=")==18
    assert any(r.get("stock_id") for r in result["sheets"])
    assert any(len(set(r["cabinets"]))==2 for r in result["sheets"])
    assert call("stock_inventory")["items"]==stock["items"]
    for sheet in result["sheets"]:
        c.preview_profile(sheet["project"],1)
    used=call("commit_stock",plan_id=result["id"],confirmed=True)
    assert stock["items"][0]["id"] not in [i["id"] for i in used["items"]]
    with pytest.raises(ValueError): call("commit_stock",plan_id=result["id"],confirmed=True)

def test_collision_and_stock_change(host):
    positions=layout()
    with pytest.raises(ValueError): call("plan_kitchen",placements=positions*2)
    plan=call("plan_kitchen",placements=positions)
    call("stock_inventory",add=[dict(width=48,height=96,thickness=.75,material="Plywood")])
    with pytest.raises(ValueError): call("commit_stock",plan_id=plan["id"],confirmed=True)

def test_grain(host):
    job=call("design_cabinet",kind="base",options={"doors":"inset","frame":True})
    plan=call("plan_kitchen",placements=[dict(cabinet_id=job["id"],angle=90)])
    found=False
    for sh in plan["sheets"]:
        for part in c.sheet_parts(sh["project"],1)["parts"]:
            if part["name"].endswith("Rail"):
                assert part["height"]==21 and part["width"]==1.5
                found=True
    assert found
