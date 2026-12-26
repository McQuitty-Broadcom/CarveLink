"""Feature and production regressions for the 0.7 cabinet recipes."""
import csv,json
from pathlib import Path
import pytest
import assembly,carvelink as c
from checks import bounds
from test_bridge import host,call

def make(kind="base",**options):
    return call("design_cabinet",kind=kind,options=options)

def place(job,**where):
    return dict(cabinet_id=job["id"],**where)

def ops(project):
    with Path(project["directory"],"operations.csv").open() as f:
        return list(csv.DictReader(f))

@pytest.mark.parametrize("style",["raised","shaker"])
def test_five_parts(host,style):
    job=call("design_cabinet",kind="upper",standard="FaceFrame",
             options=dict(doors="inset",door_style=style,hinge_pattern="blum_cup"))
    spec=job["door_spec"]
    assert spec["panel_width"]==pytest.approx((24-3-.375)/2-4.5+.375)
    assert spec["panel_height"]==pytest.approx(30-3-.25-4.5+.375)
    assert bool(spec["field"])==(style=="raised")
    assert len(ops(job["doors"]))==12 and len(ops(job["panels"]))==2
    assert sum(m["operation"]=="HINGE_35MM" for m in ops(job["doors"]))==4
    assert len([b for b in assembly.boards(job) if b[0]=="Door panel"])==2
    assert "Groove depth" in Path(job["preview"]).read_text()
    assert json.loads(Path(job["preview"]).with_name("cabinet.json").read_bytes())==job
    for section in ("doors","panels","frame","case","back"):
        assert Path(job[section]["overview"]).is_file()
    plan=call("plan_kitchen",placements=[place(job)])
    assert plan["parts"]==21
    for sheet in plan["sheets"]: c.preview_profile(sheet["project"],1)

@pytest.mark.parametrize("kind,settings",[
    ("corner",dict(blind_width=42)),("drawer",dict(drawer_heights=[6,12])),
    ("drawer",dict(slide_length=26)),("drawer",dict(slide_pattern="blum_cup")),
    ("drawer",dict(slide_pattern="slide",slide_height_mm=99)),
    ("base",dict(door_style="shaker")),("upper",dict(decorative_toe=True)),
    ("base",dict(door_style="shaker",doors="overlay",door_stile=1.55)),
    ("base",dict(door_style="raised",doors="overlay",raise_width=5)),
    ("base",dict(doors="overlay",cup_depth_mm=26)),("base",dict(toe_depth=23)),
    ("sink",dict(shelves=1)),("appliance",dict(appliance_width=22)),
    ("appliance",dict(appliance_width=29,appliance_height=26,appliance_depth=23)),
    ("unknown",{})])
def test_invalid_no_projects(host,kind,settings):
    before=set(c.projects.rglob("plan.json"))
    with pytest.raises(ValueError): make(kind,**settings)
    assert set(c.projects.rglob("plan.json"))==before

def test_open_cases(host):
    for kind in ("sink","appliance"):
        job=make(kind)
        assert "back" not in job and not any(b[0]=="Back" for b in assembly.boards(job))
        assert "Open back" in Path(job["preview"]).read_text()
    assert job["opening"]["clear_inches"]==[28.5,28.75,23.75]
    job=make("appliance",appliance_width=25,appliance_height=28,appliance_depth=23)
    assert job["opening"]["required_inches"]==[25,28,23]

def test_drawer_slide_mirrors_and_repack(host):
    job=make("drawer",slide_pattern="slide",decorative_toe=True,finished_ends="both",filler_left=1)
    assert job["hardware"]["slide pairs"]==3 and len(ops(job["boxes"]))==15
    assert len(ops(job["trim"]))==4
    assert len(list(c.projects.glob("*/plan.json")))==5
    _,_,_,pages,_,meta,_,_=c.details(job["case"]["project"],1)
    seen=[]
    for pg,ms in zip(pages,meta):
        for (_,pts),m in zip(pg,ms):
            if m["op"]!="PILOT": continue
            side,poly=pg[m["parent"]-1]
            x,_,r,_=bounds(poly)
            a,_,b,_=bounds(pts)
            center=(a+b)/2
            seen.append((side,round(25.4*(center-x if side=="Left" else r-center))))
    for side in ("Left","Right"):
        for offset in (37,261): assert seen.count((side,offset))==3
    result=call("plan_kitchen",placements=[place(job)])
    assert result["parts"]==29
    assert Path(result["labels"]).read_text().count("<svg")==29
    assert len(Path(result["cutlist"]).read_text().splitlines())==30
    n=0
    for sheet in result["sheets"]:
        c.preview_profile(sheet["project"],1)
        n+=sum(p["op"]=="PILOT" for p in c.sheet_parts(sheet["project"],1)["parts"])
    assert n==12

@pytest.mark.parametrize("angle,offset",[(0,dict(z=-29)),(90,dict(x=31)),(180,dict(z=31)),(270,dict(x=-29))])
def test_clearances(host,angle,offset):
    dr=make("drawer")
    other=make("base")
    args=[place(dr,angle=angle),place(other,**offset)]
    def check(): return call("check_clearances",placements=args)["clearance_warnings"]
    assert len(check())==3
    args[1]["y"]=40
    assert not check()

def test_swing_and_legacy(host):
    a=make("base",doors="overlay")
    b=make("drawer")
    args=[place(a,z=44),place(b,angle=180)]
    result=call("plan_kitchen",placements=args)
    assert any("together" in w for w in result["clearance_warnings"])
    for k in ("report","layout"): assert "together" in Path(result[k]).read_text()
    path=Path(a["preview"]).with_name("cabinet.json")
    del a["door_spec"]
    for field in ("door_style","blind_side"): del a["settings"][field]
    path.write_text(json.dumps(a))
    args[0]["z"]=27
    assert any("door may hit" in w for w in call("check_clearances",placements=args)["clearance_warnings"])

def test_trim_limits(host):
    job=make("corner",blind_side="right",filler_right=1,finished_ends="left")
    assert job["door_spec"]["x"]==.125
    assert next(b[1] for b in assembly.boards(job) if b[0]=="Blind cover")==24
    for angle in (0,90,180,270):
        box=call("check_clearances",placements=[place(job,angle=angle)])["bounds"][0]
        assert box[3 if angle%180==0 else 5]==43.75
    with pytest.raises(ValueError): call("check_clearances",placements=[place(job),place(job,x=43)])

def test_catalog(host):
    call("material_library",profile="Birch",settings=dict(thickness=.71,price_per_sheet=67,back_sheet_price=29))
    template=dict(pattern="blum_cup",offsets_mm=[23],depth_mm=11,diameter_mm=35)
    call("hardware_library",template="Measured",settings=template)
    job=call("design_cabinet",standard="Frameless",material_profile="Birch",options=dict(doors="overlay",hinge_pattern="Measured"))
    call("hardware_library",template="Measured",settings=dict(template,depth_mm=12))
    call("material_library",profile="Birch",settings=dict(thickness=.72,price_per_sheet=99))
    copy=call("edit_cabinet",cabinet_id=job["id"],changes=dict(width=30))
    assert copy["settings"]["thickness"]==.71 and copy["templates"]["Measured"]["depth_mm"]==11
    plan=call("plan_kitchen",placements=[place(copy)])
    assert all(p["cost"]==(67 if p["thickness"]==.71 else 29) for p in plan["sheets"])
    assert not plan["unpriced_sheets"]
    other=call("edit_cabinet",cabinet_id=copy["id"],changes=dict(material="Oak"))
    assert not other["material_profile"]
    assert call("plan_kitchen",placements=[place(other)])["unpriced_sheets"]

def test_organic_import_and_dxf_roundtrip(host):
    import ezdxf
    path=c.projects/"Inbox"/"leaf-example.svg"
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(Path(__file__).with_name(path.name).read_bytes())
    result=c.import_drawing(path.name,18,10,.75)
    parts=c.sheet_parts(result["project"],1)["parts"]
    assert len(parts)==1 and parts[0]["width"]==14
    assert parts[0]["height"]==pytest.approx(7.46317)
    assert c.preview_profile(result["project"],1)["contours"]==1
    doc=ezdxf.readfile(Path(result["directory"])/"1.dxf")
    assert not doc.audit().errors
    model=doc.modelspace()
    assert len(model)==1 and model[0].is_closed and len(model[0].vertices)==128

def test_repacked_hardware_dxf(host):
    import ezdxf
    jobs=[make("drawer",slide_pattern="slide"),make("sink",doors="overlay",door_style="raised")]
    plan=call("plan_kitchen",placements=[place(jobs[0]),place(jobs[1],x=25)])
    circles=[]
    for sheet in plan["sheets"]:
        doc=ezdxf.readfile(c.projects/sheet["project"]/"1.dxf")
        assert not doc.audit().errors
        circles.extend((p.dxf.layer,round(50.8*p.dxf.radius,5)) for p in doc.modelspace().query("CIRCLE"))
    assert circles.count(("PILOT",3))==12 and circles.count(("HINGE_35MM",35))==4

def test_override_cost(host):
    call("material_library",profile="Walnut",settings=dict(thickness=.75,price_per_sheet=90,back_sheet_price=50))
    job=call("design_cabinet",kind="base",material_profile="Walnut")
    plan=call("plan_kitchen",placements=[place(job)],price_per_sheet=80,back_sheet_price=40)
    assert all(s["cost"]==(40 if s["thickness"]==.25 else 80) for s in plan["sheets"])
