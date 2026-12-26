import json
from pathlib import Path
import pytest
from test_bridge import host,call
import carvelink as c

def test_standard_edit(host):
    call("shop_standards",standard="Maple",settings={"thickness":.72,"fit":.006,"toe_height":4.5})
    job=call("design_cabinet",kind="base",standard="Maple",options={"doors":"overlay","frame":True})
    assert c.plan(job["case"]["project"],1)[2]==.72
    assert "frame" in job and "doors" in job and Path(job["preview"]).is_file()
    changed=call("edit_cabinet",cabinet_id=job["id"],changes={"width":32,"doors":"inset"})
    assert changed["id"]!=job["id"] and changed["settings"]["width"]==32
    assert job["settings"]["width"]==24
    assert changed["settings"]["fit"]==.006
    assert c.sheet_parts(changed["doors"]["project"],1)["parts"][0]["width"]==pytest.approx((32-3-.375)/2)
    with pytest.raises(ValueError): call("edit_cabinet",cabinet_id=job["id"],changes={"typo":2})

def test_joinery(host):
    job=call("design_cabinet",kind="upper",options={"blind_stop":1,"holes_per_row":0,"doors":"overlay"})
    case=job["case"]["project"]
    parts=c.sheet_parts(case,1)["parts"]
    assert next(a for a in parts if a["op"]=="DADO")["width"]==pytest.approx(10.75)
    assert len(next(p for n,p in c.plan(case,1)[3][0] if n=="Bottom"))==8
    d=job["doors"]["project"]
    assert sum(a["op"]=="HINGE_35MM" for a in c.sheet_parts(d,1)["parts"])==4
    assert job["hardware"]["hinges"]==4
    panel=c.draw([[(1,1),(20,1),(20,30),(1,30)]],48,96,.75)["project"]
    for kind,expected in [("dowel","DOWEL"),("mortise","MORTISE"),("blind_dado","DADO")]:
        r=call("joinery_feature",project=panel,sheet=1,index=1,kind=kind,x=3,y=4)
        assert c.sheet_parts(r["project"],1)["parts"][-1]["op"]==expected
    t=call("joinery_feature",project=panel,sheet=1,index=1,kind="tenon",x=0,y=3)
    assert len(c.plan(t["project"],1)[3][0][0][1])>4

def test_slide(host):
    panel=c.draw([[(1,1),(20,1),(20,30),(1,30)]],48,96,.75)["project"]
    result=call("hardware_boring",project=panel,sheet=1,index=1,pattern="slide",positions_mm=[100,200],offsets_mm=[37,261])
    assert call("plan_toolpaths",project=result["project"],sheet=1)["groups"][0]["count"]==4
    with pytest.raises(ValueError): call("hardware_boring",project=panel,sheet=1,index=1,pattern="slide",positions_mm=[100],offsets_mm=[700])
def test_library(host):
    r=call("hardware_library",template="slide32",settings=dict(pattern="slide",offsets_mm=[37,69],diameter_mm=3,depth_mm=7))
    assert "blum_cup" in r and "slide32" in r
    panel=c.draw([[(1,1),(20,1),(20,30),(1,30)]],48,96,.75)["project"]
    job=call("hardware_boring",project=panel,sheet=1,index=1,pattern="slide32",positions_mm=[100])
    g=call("plan_toolpaths",project=job["project"],sheet=1)["groups"][0]
    assert g["count"]==2 and g["depth_inches"]==pytest.approx(7/25.4,abs=.000001)
