from pathlib import Path
import sqlite3
import os
import pytest
import carvelink as c
from test_bridge import host, call, load_job, select

def plan(key,**kwargs):
    return call("plan_toolpaths",project=key,sheet=1,**kwargs)

def batch(key,proposal,**kwargs):
    return call("stage_toolpaths",project=key,sheet=1,review_id=proposal["review_id"],**kwargs)

@pytest.mark.parametrize("metric",[True,False])
def test_schedule(host,metric):
    key=load_job(host,mm=metric)
    proposal=plan(key,profile_depth_inches=.125)
    assert [g["layer"] for g in proposal["groups"]]==["SHELF_PIN_5MM","DADO","PROFILE_OUTSIDE"]
    assert [g["count"] for g in proposal["groups"]]==[76,4,6]
    assert Path(proposal["preview"]).exists()
    assert c.queue_status()=="Idle"
    batch(key,proposal,profile_depth_inches=.125)
    host.auto=True
    assert host.main(""),host.last
    assert [host.paths[i].count for i in (1,2,3)]==[76,4,6]
    scale=25.4 if metric else 1
    assert [host.paths[i].depth for i in (1,2,3)]==pytest.approx([10/25.4*scale,.25*scale,.125*scale],abs=.00002)
    assert not len(host.chosen)
    assert len(c.inspect_job()["toolpaths"])==3
    assert call("execution_history")[0]["completed_groups"]==3
    with pytest.raises(ValueError): batch(key,proposal,profile_depth_inches=.125)
    with pytest.raises(ValueError): call("undo_import",project=key,sheet=1,confirmed=True)

def test_bind_review(host):
    key=load_job(host)
    proposal=plan(key)
    assert len(proposal["groups"])==2
    with pytest.raises(ValueError): batch(key,proposal,profile_depth_inches=.1)
    with pytest.raises(ValueError): plan(key,profile_depth_inches=.75)
    assert c.queue_status()=="Idle"

@pytest.mark.parametrize("change",["geometry","layer","cancel","diameter","selection","different_import"])
def test_preflight(host,change):
    key=load_job(host)
    batch(key,plan(key))
    host.auto=True
    if change=="geometry": host.shapes[1].GetContour()[2].x+=1
    if change=="layer": host.layers[1].Name="Other"
    if change=="cancel": host.abort=True
    if change=="diameter": host.auto=False
    if change=="selection": host.pick("DADO")
    if change=="different_import": host.shapes[1].Id.AsString=lambda *_:"another"
    assert not host.main("")
    assert not len(host.paths)
    assert "BATCH" in c.queue_status()

def test_partial_failure(host):
    key=load_job(host)
    batch(key,plan(key))
    host.auto=True
    host.fail_at=2
    assert not host.main("")
    assert len(host.paths)==1 and not len(host.chosen)
    data=call("execution_history")[0]
    assert data["state"]=="failed" and data["completed_groups"]==1
    assert c.queue_status()=="Idle"

def test_undo(host):
    key=load_job(host)
    with pytest.raises(ValueError): call("undo_import",project=key,sheet=1)
    call("undo_import",project=key,sheet=1,confirmed=True)
    assert host.main(""),host.last
    assert c.inspect_job()["blank"]
    assert not len(host.paths)

def test_undo_refuses_edit(host):
    key=load_job(host)
    call("undo_import",project=key,sheet=1,confirmed=True)
    host.shapes[2].GetContour()[2].x+=1
    assert not host.main("")
    assert not c.inspect_job()["blank"]

def test_wait(host):
    host.main("")
    stamp=c.inspect_job()["modified"]
    assert call("wait_for_job",after=stamp,timeout_seconds=0)["status"]=="timeout"
    assert call("wait_for_job",after=stamp-1,timeout_seconds=0)["blank"]

def test_feed_lookup(host,tmp_path,monkeypatch):
    monkeypatch.setenv("PROGRAMDATA",str(tmp_path))
    db=tmp_path/"Vectric/VCarve Pro/V12.5/ToolDatabase/tools.vtdb"
    db.parent.mkdir(parents=True)
    conn=sqlite3.connect(db)
    conn.executescript("""
    CREATE TABLE tool_geometry(id,name_format,tool_type,units,diameter,num_flutes);
    INSERT INTO tool_geometry VALUES(1,'Quarter spiral',1,1,.25,2);
    CREATE TABLE tool_tree_entry(tool_geometry_id,name);
    CREATE TABLE tool_entity(tool_geometry_id,tool_cutting_data_id,material_id,machine_id);
    INSERT INTO tool_entity VALUES(1,2,3,4);
    CREATE TABLE tool_cutting_data(id,rate_units,feed_rate,plunge_rate,spindle_speed,stepdown,length_units);
    INSERT INTO tool_cutting_data VALUES(2,1,10,5,10000,.1,1);
    CREATE TABLE material(id,name);
    INSERT INTO material VALUES(3,'test board');
    CREATE TABLE machine(id,name);
    INSERT INTO machine VALUES(4,'test router');
    """)
    conn.close()
    result=c.tools()[0]
    assert result["name"]=="Quarter spiral"
    assert result["feed_rate"]==10 and result["stepdown"]==.1 and result["spindle_speed"]==10000
    assert result["material"]=="test board" and result["machine"]=="test router"
def test_wrong_project(host):
    key=load_job(host)
    other=call("upper_cabinet",dado_depth=.125)["case"]["project"]
    with pytest.raises(ValueError): batch(other,plan(other))
    assert c.queue_status()=="Idle"
