import pytest
from pathlib import Path
import carvelink as c
from vectors import read
import ezdxf
from lupa import LuaRuntime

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

def test_queue(local):
    c.stage_sheet(local,1)
    with pytest.raises(ValueError): c.stage_sheet(local,2)
    assert local in c.queue_status()
    c.cancel_pending()
    assert c.queue_status()=="Idle"

def test_lua_adapter(local):
    c.stage_sheet(local,1)
    lua=LuaRuntime()
    lua.execute("""
    function DisplayMessageBox(s) end
    function Point2D(x,y) return {x,y} end
    function Contour() return {AppendPoint=table.insert,LineTo=table.insert} end
    function CreateCadContour(c) return c end
    function MaterialBlock() return {Thickness=.75} end
    function ToolpathManager() return {GetHeadPosition=function() return nil end} end
    shapes={}
    function VectricJob()
      return {Name="New",MinX=0,MinY=0,IsSingleSided=true,IsWrappedModel=function() return false end,
        Selection={GetHeadPosition=function() return nil end},Exists=true,InMM=false,XLength=48,YLength=96,MaterialBlock={Thickness=.75},
        LayerManager={GetHeadPosition=function() return nil end,GetLayerWithName=function() return {AddObject=function(self,s) table.insert(shapes,s) end} end},
        Refresh2DView=function() end}
    end
    """)
    lua.execute(Path("CarveLink.lua").read_text(encoding="utf-8-sig"))
    assert lua.globals().main("") and len(lua.globals().shapes)==len(c.plan(local,1)[3][0])
    assert c.queue_status()=="Idle"


