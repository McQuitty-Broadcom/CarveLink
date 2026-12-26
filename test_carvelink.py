import pytest
from pathlib import Path
import carvelink as c
from vectors import read
import ezdxf
from test_bridge import host

@pytest.fixture
def local(tmp_path,monkeypatch):
    monkeypatch.setattr(c,"projects",tmp_path/"Projects")
    monkeypatch.setattr(c,"home",tmp_path/"CarveLink")
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    return c.cabinet(25,34.5,20.75,.75,2)["project"]

def test_case(local):
    w,h,t,pages,_=c.plan(local,1)
    assert sum(map(len,pages))==7 and len(pages)>1
    for i,page in enumerate(pages,1):
        for ext in ["dxf","svg"]:
            path=c.projects/local/f"{i}.{ext}"
            assert read(path,w,h)==[list(map(tuple,pts)) for _,pts in page]
            if ext=="dxf":
                assert len(ezdxf.readfile(path).modelspace())==len(page)
        assert c.preview_profile(local,i)["contours"]==len(page)

def test_invalid(local):
    with pytest.raises(ValueError): c.cabinet(1,3,10)
    with pytest.raises(ValueError): c.move_part(local,1,1,-30,0)
    with pytest.raises(ValueError): c.import_drawing("../leak.svg",10,20,1)
    with pytest.raises(ValueError): c.stage_sheet(local,999)

def test_queue(host):
    local=c.cabinet(25,34.5,20.75,.75,2)["project"]
    host.main("")
    c.stage_sheet(local,1)
    with pytest.raises(ValueError): c.stage_sheet(local,2)
    assert local in c.queue_status()
    c.cancel_pending()
    assert c.queue_status()=="Idle"

def test_lua_adapter(host):
    local=c.cabinet(25,34.5,20.75,.75,2)["project"]
    host.main("")
    c.stage_sheet(local,1)
    assert host.main("") and len(host.shapes)==len(c.plan(local,1)[3][0])
    assert c.queue_status()=="Idle"
