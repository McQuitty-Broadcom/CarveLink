import json, os, sys, subprocess
from pathlib import Path
import pytest
import bridge, carvelink as c, production
from test_bridge import call,host

def test_missing_public(host,tmp_path,monkeypatch):
    monkeypatch.delenv("PUBLIC",raising=False)
    monkeypatch.setattr(bridge,"common_documents",lambda:tmp_path,raising=False)
    dest=tmp_path/"Vectric Files/Gadgets/VCarve Pro V12.5/CarveLink/CarveLink.lua"
    dest.parent.mkdir(parents=True)
    dest.write_bytes(Path("CarveLink.lua").read_bytes())
    d=call("diagnostics")
    assert d["matching_gadget"] and d["gadget_status"]=="matched"
    dest.write_bytes(b"old")
    assert call("diagnostics")["gadget_status"]=="different"
    dest.unlink()
    assert call("diagnostics")["gadget_status"]=="missing"

def test_filtered_programdata(host,monkeypatch):
    monkeypatch.delenv("PROGRAMDATA",raising=False)
    assert isinstance(c.tools(limit=1),list)

def test_corrupt_cache_and_queue(host):
    (c.home/"updates.json").write_text("[]")
    (c.home/bridge.PENDING).write_text("broken")
    diag=call("diagnostics")
    assert not diag["updates"]["automatic"]
    assert "malformed" in diag["queue"].lower()
    assert (c.home/bridge.PENDING).exists()

def test_inventory_interruption(host):
    entry=dict(width=12,height=20,thickness=.75)
    prior=call("stock_inventory",add=[entry])
    code="""import os,production,sys
from pathlib import Path
from types import SimpleNamespace
with production.stock_file(SimpleNamespace(projects=Path(sys.argv[1]))) as s:
    s['items']=[]
    os._exit(41)
"""
    assert subprocess.run([sys.executable,"-c",code,str(c.projects)]).returncode==41
    assert call("stock_inventory")==prior
    with production.stock_file(c):
        with pytest.raises(ValueError,match="busy"): call("stock_inventory",add=[entry])
    assert call("stock_inventory")==prior

def test_sync_review(host):
    original=c.draw([[(1,1),(4,1),(4,3),(1,3)]],12,18,.75)
    folder=c.projects/"Inbox"
    folder.mkdir()
    path=folder/"edit.svg"
    path.write_text('<svg viewBox="0 0 12 18"><rect x="2" y="15" width="4" height="2"/></svg>')
    ref=dict(project=original["project"],filename=path.name)
    review=call("sync_project",**ref)
    assert review["changed"]==[1] and "project" not in review
    with pytest.raises(ValueError): call("sync_project",**ref,review_id="old")
    result=call("sync_project",**ref,review_id=review["review_id"])
    assert c.sheet_parts(result["project"],1)["parts"][0]["width"]==4
    assert c.sheet_parts(ref["project"],1)["parts"][0]["width"]==3
    path.write_text(path.read_text().replace('width="4"','width="5"'))
    with pytest.raises(ValueError): call("sync_project",**ref,review_id=review["review_id"])
    with pytest.raises(ValueError): call("sync_project",project=ref["project"],filename="../edit.svg")

def test_sync_no_lost_features(host):
    k=call("upper_cabinet")["case"]["project"]
    folder=c.projects/"Inbox"
    folder.mkdir()
    (folder/"sheet.svg").write_bytes((c.projects/k/"1.svg").read_bytes())
    with pytest.raises(ValueError,match="operation"): call("sync_project",project=k,filename="sheet.svg")

def test_sync_physical_size(host):
    project=c.draw([[(1,1),(4,1),(4,3),(1,3)]],12,18,.75)["project"]
    folder=c.projects/"Inbox"
    folder.mkdir()
    (folder/"edit.svg").write_text('<svg width="6in" height="9in" viewBox="0 0 12 18"><rect x="2" y="15" width="4" height="2"/></svg>')
    with pytest.raises(ValueError,match="physical"):
        call("sync_project",project=project,filename="edit.svg")
    (folder/"unitless.dxf").write_text("0\nSECTION\n2\nENTITIES\n0\nENDSEC\n0\nEOF\n")
    with pytest.raises(ValueError,match="declared"):
        call("sync_project",project=project,filename="unitless.dxf")


def test_protect_config_edits(tmp_path):
    from installer import config_change
    exe=tmp_path/"CarveLink.exe"
    before=b"\xef\xbb\xbf[other]\nactive=true\n"
    registered=config_change(before,exe)
    assert config_change(registered,exe,True)==before
    custom=registered+b"enabled=false\n"
    assert config_change(custom,exe,True)==custom


def test_cache_version(host):
    (c.home/"updates.json").write_text(json.dumps(dict(version="0.6.0-alpha",latest="0.7.0-alpha",automatic=False,available=True)))
    assert call("diagnostics")["updates"]["available"] is False
