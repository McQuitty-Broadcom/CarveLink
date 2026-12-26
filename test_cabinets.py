from pathlib import Path
import os
import pytest
from test_bridge import host,load_job,select
from itertools import combinations
import carvelink as c
from cabinetry import drawers, doors

@pytest.fixture
def workspace(tmp_path,monkeypatch):
    monkeypatch.setattr(c,"projects",tmp_path/"projects")
    monkeypatch.setattr(c,"home",tmp_path/"CarveLink")
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    return tmp_path

def test_drawers(workspace):
    result=c.drawer_cabinet(25,34.5,20.75,[7,11,16])
    assert result["boxes"]["sheets"]==1 and result["case"]["sheets"]==2
    for key,count,stock in [("case",8,.75),("boxes",15,.5)]:
        data=result[key]
        items=[]
        for n in range(1,data["sheets"]+1):
            page=c.sheet_parts(data["project"],n)
            assert page["thickness"]==stock
            for a,b in combinations(page["parts"],2):
                assert any(a[axis]+a[dim]+.75<=b[axis] or b[axis]+b[dim]+.75<=a[axis]
                           for axis,dim in [("x","width"),("y","height")])
            items.extend(page["parts"])
        assert len(items)==count
    assert all(it["width"]==22.5 for it in items if it["name"].startswith("Floor"))
    assert all(it["width"]==21.5 for it in items if it["name"].startswith("End"))

def test_doors(workspace):
    panels,_=doors(30,34,20,.75,1,.125)
    assert panels[-1].width*2+.375==30
    assert panels[-1].height+.25==34
    assert c.door_cabinet(30,34,20)["sheets"]>=2

@pytest.mark.parametrize("width,depth,heights",[(25,15,[7,11,16]),(25,20,[7,11,17]),(25,20,[2,16,16]),(3,20,[7,11,16])])
def test_impossible(width,depth,heights):
    with pytest.raises(ValueError):
        drawers(width,34.5,depth,.75,heights,.5,18,.5,.125)

def test_refuse_through(host):
    load_job(host)
    select(host,"PROFILE_OUTSIDE")
    with pytest.raises(ValueError): c.stage_profile("outside",.8)
    assert host.used is None and c.queue_status()=="Idle"

def test_reject_wrong_sheet(host):
    host.main("")
    key=c.cabinet(24,30,12)["project"]
    c.stage_sheet(key,1)
    host.MaterialBlock=lambda: {"Thickness":.25}
    assert not host.main("") and "thickness" in host.last
    assert c.queue_status()!="Idle"

def test_randomized_nesting():
    from design import Part,nest
    import random
    rng=random.Random(86)
    for _ in range(250):
        margin=rng.choice([.375,.5,.75,1])
        panels=[Part(f"P{i}",rng.randint(2,90)/2,rng.randint(2,180)/2,rng.randint(1,4)) for i in range(rng.randint(1,15))]
        pages=nest(panels,48,96,margin)
        assert sum(map(len,pages))==sum(p.quantity for p in panels)
        for page in pages:
            for name,pts in page:
                x,y=pts[0]
                a,b=pts[2]
                p=panels[int(name[1:])]
                assert (a-x,b-y)==(p.width,p.height)
                assert min(x,y,48-a,96-b)>=margin
            for (_,a),(_,b) in combinations(page,2):
                assert any(a[2][i]+margin<=b[0][i] or b[2][i]+margin<=a[0][i] for i in [0,1])

def test_overview(workspace):
    result=c.door_cabinet(30,35,18)
    page=Path(result["overview"])
    assert page.exists()
    for i in range(1,result["sheets"]+1):
        assert f'{i}.svg' in page.read_text(encoding="utf-8")
        assert (page.parent/f"{i}.dxf").exists()
