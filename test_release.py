import json
from pathlib import Path
import pytest
import ezdxf
import carvelink as c
from test_cabinets import make_host

@pytest.fixture(autouse=True)
def local(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    monkeypatch.setattr(c,"projects",tmp_path/"Projects")
    monkeypatch.setattr(c,"home",tmp_path/"CarveLink")
    c.home.mkdir()
    return tmp_path

def call(name,**kw):
    return c.app._tool_manager.get_tool(name).fn(**kw)

@pytest.mark.parametrize("points",[
    [(1,1),(2,2),(3,3)],[(1,1),(3,3),(3,1),(1,3)],
    [(1,1),(1,3),(4,1),(2,4)],[(1,1),(1,1),(4,2),(4,4)],
    [(1,1),(3,1),(2,1),(3,2)],[(1,1),(1.0000001,1),(4,2),(3,2)]])
def test_bad_ring(points):
    with pytest.raises(ValueError): c.draw([points],48,96,.75)

def test_overlap():
    key=c.draw([[(1,1),(3,1),(3,3),(1,3)],[(3.1,1),(5,1),(5,3),(3.1,3)]],48,96,.75)["project"]
    for f in (c.preview_profile,c.stage_sheet):
        with pytest.raises(ValueError,match="clearance"): f(key,1)
    with pytest.raises(ValueError): c.move_part(key,1,2,-.5,0)
    assert c.queue_status()=="Idle"

@pytest.mark.parametrize("attr",['display="none"','visibility="hidden"','style="opacity:0"','transform="translate(5)"'])
def test_hidden(attr):
    inbox=c.projects/"Inbox"
    inbox.mkdir(parents=True)
    (inbox/"a.svg").write_text(f'<svg viewBox="0 0 10 10"><g {attr}><rect x="1" y="2" width="4" height="3"/></g></svg>')
    with pytest.raises(ValueError): c.import_drawing("a.svg",10,10,.75)

def test_upper():
    case=call("upper_cabinet")["case"]
    key=case["project"]
    assert case["sheets"]==1
    res=c.preview_profile(key,1)
    assert res["contours"]==6
    assert res["operations"]=={"DADO":4,"PROFILE_OUTSIDE":6,"SHELF_PIN_5MM":76}
    dx=ezdxf.readfile(c.projects/key/"1.dxf")
    assert len(dx.modelspace().query("CIRCLE"))==76
    assert call("generate_cutlist",project=key)["parts"]==6
    data=c.sheet_parts(key,1)["parts"]
    side=next(a["index"] for a in data if a["name"]=="Left")
    result=c.move_part(key,1,side,.01,0)["project"]
    assert (c.projects/result/"assembly.txt").read_bytes()==(c.projects/key/"assembly.txt").read_bytes()
    new=c.sheet_parts(result,1)["parts"]
    for a,b in zip(data,new):
        delta=.01 if a.get("parent")==side or a["index"]==side else 0
        assert b["x"]==pytest.approx(a["x"]+delta)
    c.stage_sheet(key,1)
    assert (c.home/"pending-v3.txt").read_text().count("SHELF_PIN_5MM")==76

@pytest.mark.parametrize("name",["base_cabinet","upper_cabinet"])
def test_joinery(name):
    res=call(name,thickness=.72,fit=.006,rabbet_depth=.25)
    case=res["case"]
    counts=[c.preview_profile(case["project"],i+1)["operations"] for i in range(case["sheets"])]
    assert sum(x.get("RABBET",0) for x in counts)==2
    assert sum(x.get("DADO",0) for x in counts)==4
    assert c.sheet_parts(res["back"]["project"],1)["thickness"]==.25

def test_expired():
    g=make_host()
    g.main("")
    c.stage_profile("on",.1)
    f=c.home/"pending-v3.txt"
    f.write_text("1 "+f.read_text().split(" ",1)[1])
    assert "Expired" in c.queue_status()
    assert not g.main("") and g.used is None

@pytest.mark.parametrize("change",["objid","minx","layername"])
def test_changed(change):
    g=make_host()
    g.main("")
    c.stage_profile("outside",.1)
    g[change]=1 if change=="minx" else "DADO"
    assert not g.main("") and g.used is None

@pytest.mark.parametrize("op",["DRILL","POCKET"])
def test_native(op):
    g=make_host()
    if op=="DRILL":
        g.tooltype=2
        g.dia=5
        g.layername="SHELF_PIN_5MM"
        g.main("")
        c.stage_drilling()
    else:
        g.layername="DADO"
        g.main("")
        c.stage_pocket(.25)
    assert g.main(""),g.last
    assert g.used.CutDepth==pytest.approx(10 if op=="DRILL" else 6.35)
    assert c.queue_status()=="Idle"

def test_nonempty():
    key=c.cabinet(24,30,12)["project"]
    c.stage_sheet(key,1)
    g=make_host()
    assert not g.main("") and "blank" in g.last
    assert key in c.queue_status()

def test_install_config(local):
    from installer import config_change
    original=b'# carvelink is mentioned in this comment\n[other]\nactive=true\n'
    exe=local/"CarveLink.exe"
    changed=config_change(original,exe)
    assert b"[mcp_servers.carvelink]" in changed
    assert config_change(changed,exe)==changed
    assert config_change(changed,exe,True)==original

def test_restore_on_error(local,monkeypatch):
    import installer
    one,two=local/"a",local/"b"
    one.write_bytes(b"old")
    original=installer.write_atomic
    def write(path,data):
        if path==two: raise PermissionError("test")
        original(path,data)
    monkeypatch.setattr(installer,"write_atomic",write)
    with pytest.raises(PermissionError): installer.transaction({one:b"new",two:b"two"})
    assert one.read_bytes()==b"old" and not two.exists()

def test_legacy_project():
    key=c.cabinet(24,30,12)["project"]
    plan=c.projects/key/"plan.json"
    plan.write_text(json.dumps(json.loads(plan.read_text())[:4]))
    assert c.preview_profile(key,1)["contours"]>0

def test_dogbone():
    key=call("base_cabinet")["case"]["project"]
    rows=c.sheet_parts(key,1)["parts"]
    side=next(a["index"] for a in rows if a["name"]=="Left")
    relief=call("add_dogbones",project=key,sheet=1,index=side)
    assert len(c.plan(relief["project"],1)[3][0][side-1][1])>6
    c.preview_profile(relief["project"],1)

def test_all_jobs():
    for name in ("base_cabinet","upper_cabinet","pantry_cabinet"):
        case=call(name)["case"]
        for i in range(1,case["sheets"]+1):
            c.preview_profile(case["project"],i)
        new=call("optimize_nesting",project=case["project"],allow_rotation=True)
        for i in range(1,new["sheets"]+1):
            c.preview_profile(new["project"],i)
        assert call("generate_cutlist",project=new["project"])["parts"]==call("generate_cutlist",project=case["project"])["parts"]

def test_snapshot_clock_skew(monkeypatch):
    import time
    stamp=time.time()
    monkeypatch.setattr(c,"inspect_job",lambda:dict(datum_ok=True,selected=1,modified=stamp,thickness=.75,signature="111"))
    monkeypatch.setattr(time,"time",lambda:stamp-.01)
    c.stage_profile("outside",.125)
    c.cancel_pending()
    for skew in (-10,601):
        monkeypatch.setattr(time,"time",lambda:stamp+skew)
        with pytest.raises(ValueError): c.stage_profile("outside",.125)
