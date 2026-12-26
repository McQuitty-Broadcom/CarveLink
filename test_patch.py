"""0.6.1 regression checks in isolated user and VCarve fixtures."""
import sys
from pathlib import Path
import pytest
import carvelink as c
import assembly, installer
from test_bridge import host,call

def test_project_diameter(host):
    host.main("")
    p=call("upper_cabinet",cutter=.375)["case"]["project"]
    assert call("validate_geometry",project=p,sheet=1)["cutter"]==.375
    assert call("validate_job",project=p,sheet=1)["cutter"]==.375
    assert c.preview_profile(p,1)["cutter"]==.375
    for name in ["validate_job","validate_geometry"]:
        with pytest.raises(ValueError,match="cutter"): call(name,project=p,sheet=1,cutter=.25)
    with pytest.raises(ValueError,match="cutter"): c.preview_profile(p,1,.25)
    q=call("optimize_nesting",project=p)["project"]
    assert c.details(q,1)[-1]==.375
    assert call("plan_toolpaths",project=p,sheet=1)["groups"][1]["diameter_inches"]==.375
    assert c.queue_status()=="Idle"

@pytest.mark.parametrize("opts",[dict(rail=9),dict(rail=10),dict(stile=12),dict(stile=13)])
def test_frame_opening(host,opts):
    with pytest.raises(ValueError,match="opening"):
        call("design_cabinet",options=dict(frame=True,height=18,holes_per_row=0,shelves=0,**opts))
    assert not list(c.projects.glob("*/plan.json"))

@pytest.mark.parametrize("kind",["upper","pantry","base"])
@pytest.mark.parametrize("framed",[True,False])
def test_inset_openings(host,kind,framed):
    job=call("design_cabinet",kind=kind,options=dict(thickness=.72,fit=.006,doors="inset",frame=framed))
    items=assembly.boards(job)
    door=next(p for p in items if p[0]=="Door")
    bottom=next(p for p in items if p[0]==("Rail" if framed else "Bottom"))
    top=next(p for p in items if p[0]==("Rail" if framed else "Stretcher" if kind=="base" else "Top") and p[2]>bottom[2])
    assert door[2]-(bottom[2]+bottom[5])==pytest.approx(.125)
    assert top[2]-(door[2]+door[5])==pytest.approx(.125)
    assert c.sheet_parts(job["doors"]["project"],1)["parts"][0]["height"]==pytest.approx(door[5])

def test_clean_install_and_restore(host,monkeypatch,tmp_path):
    from tkinter import messagebox
    for k in ["PUBLIC","USERPROFILE"]: monkeypatch.setenv(k,str(tmp_path))
    exe=tmp_path/"setup.exe"
    monkeypatch.setattr(sys,"executable",str(exe))
    monkeypatch.setattr(sys,"argv",[str(exe)])
    monkeypatch.setattr(messagebox,"showinfo",lambda *_:None)
    monkeypatch.setattr(messagebox,"askyesno",lambda name,msg:name!="VCarve Pro 12.5")
    exe.write_bytes(b"first")
    installer.setup(c.home)
    gadget=tmp_path/"Documents/Vectric Files/Gadgets/VCarve Pro V12.5/CarveLink/CarveLink.lua"
    assert not gadget.exists()
    monkeypatch.setattr(messagebox,"askyesno",lambda *_:True)
    exe.write_bytes(b"second")
    installer.setup(c.home)
    original=gadget.read_bytes()
    gadget.write_bytes(b"edited gadget")
    monkeypatch.setattr(sys,"argv",[str(exe),"--rollback"])
    with pytest.raises(ValueError,match="modified"): installer.setup(c.home)
    assert gadget.read_bytes()==b"edited gadget"
    assert (c.home/"CarveLink.exe").read_bytes()==b"second"
    gadget.write_bytes(original)
    installer.setup(c.home)
    assert not gadget.exists()
    assert (c.home/"CarveLink.exe").read_bytes()==b"first"
