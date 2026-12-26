"""Exercise actual Python queue and gadget with an in-memory Vectric host."""
from pathlib import Path
import os
import time
import pytest
from lupa import LuaRuntime
import carvelink as c

def call(name, **kwargs):
    import asyncio,inspect
    result=c.app._tool_manager.get_tool(name).fn(**kwargs)
    return asyncio.run(result) if inspect.isawaitable(result) else result

HOST = """
mm=false
minx=0
shapes={}
paths={}
layers={}
chosen={}
dia=6.35
tooltype=1
function DisplayMessageBox(s) last=s end
function Point2D(x,y) return {x=x,y=y} end
function Contour()
  local c={AppendPoint=table.insert,LineTo=table.insert}
  function c:GetHeadPosition() return 1 end
  function c:GetNext(i)
    return {StartPoint2D=self[i],EndPoint2D=self[i+1],IsLineType=true},i+1<#self and i+1 or nil
  end
  return c
end
function CreateCadContour(c)
  return {GetBoundingBox=function()
    local b={MinX=1e6,MinY=1e6,MaxX=0,MaxY=0}
    for _,v in ipairs(c) do
      b.MinX=math.min(b.MinX,v.x) b.MaxX=math.max(b.MaxX,v.x)
      b.MinY=math.min(b.MinY,v.y) b.MaxY=math.max(b.MaxY,v.y)
    end
    return b
  end,GetContour=function() return c end}
end
function MaterialBlock() return {Thickness=mm and 19.05 or .75} end
function iter(t)
  return {GetHeadPosition=function() return #t>0 and 1 or nil end,
    GetNext=function(_,i) return t[i],i<#t and i+1 or nil end}
end
function VectricJob()
  local lm=iter(layers)
  function lm:GetLayerWithId(id) return layers[id] end
  function lm:GetLayerWithName(name)
    for _,l in ipairs(layers) do if l.Name==name then return l end end
    local id=#layers+1
    local objects={}
    local l=iter(objects)
    l.Name=name
    l.IsEmpty=true
    function l:AddObject(s)
      if fail_after==#shapes then error("host error") end
      local n=#shapes+1
      s.Id={AsString=function() return "id"..n end}
      s.LayerId=id
      shapes[n]=s
      table.insert(objects,s)
      self.IsEmpty=false
    end
    function l:RemoveObject(s)
      for i,o in ipairs(objects) do if o==s then
        table.remove(objects,i)
        self.IsEmpty=#objects==0
        return s
      end end
    end
    layers[id]=l
    return l
  end
  local sel=iter(chosen)
  function sel:Clear() for i=#chosen,1,-1 do chosen[i]=nil end end
  function sel:Add(o) table.insert(chosen,o) end
  function sel:GroupSelectionFinished() end
  return {Name="New",MinX=minx,MinY=0,IsSingleSided=true,IsWrappedModel=function() return false end,
    Exists=true,InMM=mm,XLength=mm and 1219.2 or 48,YLength=mm and 2438.4 or 96,
    LayerManager=lm,Selection=sel,Refresh2DView=function() end}
end
function pick(layer)
  for _,s in ipairs(shapes) do if layers[s.LayerId].Name==layer then chosen={s} return end end
  error(layer)
end
function ToolpathManager()
  local mgr=iter(paths)
  function mgr:CreateProfilingToolpath(name,tool,p)
    if fail or fail_at==#paths+1 then return nil end
    used=p
    table.insert(paths,{Name=name,depth=p.CutDepth,count=#chosen})
    return true
  end
  mgr.CreateDrillingToolpath=mgr.CreateProfilingToolpath
  function mgr:CreatePocketingToolpath(name,tool,clear,p) return self:CreateProfilingToolpath(name,tool,p) end
  return mgr
end
Tool={END_MILL=1,THROUGH_DRILL=2}
function ToolDatabase() return {SelectTool=function()
  if abort then return nil end
  if auto then
    local drill=last:find("DRILL")
    return {ToolType=drill and 2 or 1,ToolDia=drill and 5 or 6.35,InMM=true}
  end
  return {ToolType=tooltype,ToolDia=dia,InMM=true}
end} end
ProfileParameterData=setmetatable({PROFILE_OUTSIDE=4,PROFILE_INSIDE=5,PROFILE_ON=6},{__call=function() return {} end})
function RampingData() return {} end
DrillParameterData=RampingData PocketParameterData=RampingData
LeadInOutData=RampingData
ToolpathPosData=RampingData
GeometrySelector=RampingData
"""
@pytest.fixture
def host(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    monkeypatch.setattr(c,"home",tmp_path/"CarveLink")
    monkeypatch.setattr(c,"projects",tmp_path/"Projects")
    c.home.mkdir(exist_ok=True)
    lua=LuaRuntime()
    lua.execute(HOST)
    lua.execute(Path("CarveLink.lua").read_text(encoding="utf-8-sig"))
    return lua.globals()

def load_job(g,mm=True,**kwargs):
    g.mm=mm
    g.main("")
    key=call("upper_cabinet",**kwargs)["case"]["project"]
    c.stage_sheet(key,1)
    assert g.main(""),g.last
    assert len(g.shapes)==86
    return key

def select(g,layer):
    g.pick(layer)
    g.main("")

def test_blank_required(host):
    key=c.cabinet(24,30,12)["project"]
    with pytest.raises(ValueError): c.stage_sheet(key,1)
    host.main("")
    f=next(c.home.glob("job-*.txt"))
    os.utime(f,(time.time()-601,)*2)
    with pytest.raises(ValueError): c.stage_sheet(key,1)
    assert c.queue_status()=="Idle"

def test_mismatch(host):
    host.main("")
    key=c.draw([[(1,1),(4,1),(3,3)]],20,10,.75)["project"]
    with pytest.raises(ValueError): c.stage_sheet(key,1)

def test_diagnostics_wrong_config(host,tmp_path,monkeypatch):
    monkeypatch.setenv("USERPROFILE",str(tmp_path))
    (tmp_path/".codex").mkdir()
    (tmp_path/".codex/config.toml").write_text('[mcp_servers.carvelink]\ncommand="wrong.exe"')
    assert not call("diagnostics")["codex_config"]

def test_depth(host):
    load_job(host)
    select(host,"DADO")
    with pytest.raises(ValueError): c.stage_pocket(.5)
    c.stage_pocket(.25)
    assert host.main(""),host.last
    assert host.used.CutDepth==pytest.approx(6.35)

def test_drill(host):
    load_job(host,pin_depth_mm=8)
    select(host,"SHELF_PIN_5MM")
    host.tooltype=2
    host.dia=5
    with pytest.raises(ValueError): c.stage_drilling()
    c.stage_drilling(8)
    assert host.main(""),host.last
    assert host.used.CutDepth==pytest.approx(8,abs=.00002)

@pytest.mark.parametrize("edit",["layer","vertex","id","datum"])
def test_changed(host,edit):
    load_job(host)
    select(host,"SHELF_PIN_5MM")
    host.tooltype=2
    host.dia=5
    c.stage_drilling()
    obj=host.chosen[1]
    if edit=="layer": host.layers[obj.LayerId].Name="Custom"
    if edit=="vertex": obj.GetContour()[3].x+=.05
    if edit=="id": obj.Id.AsString=lambda *_:"unrelated"
    if edit=="datum": host.minx=1
    assert not host.main("")
    assert host.used is None

def test_profile(host):
    load_job(host)
    select(host,"PROFILE_OUTSIDE")
    with pytest.raises(ValueError): c.stage_profile("outside",.8)
    c.stage_profile("outside",.125)
    host.dia=3.175
    assert not host.main("") and host.used is None
    host.dia=6.35
    assert host.main(""),host.last
    assert host.used.CutDepth==pytest.approx(3.175)
    assert host.used.ProfileSide==4
    assert c.inspect_job()["toolpaths"]

def test_failure_record(host):
    load_job(host)
    select(host,"DADO")
    c.stage_pocket(.25)
    host.fail=True
    assert not host.main("")
    assert call("execution_history")[0]["state"]=="failed"
    assert c.queue_status()=="Idle"

def test_stock_change(host):
    key=load_job(host)
    host.MaterialBlock=lambda: {"Thickness":25.4}
    select(host,"DADO")
    with pytest.raises(ValueError): c.stage_pocket(.25)

