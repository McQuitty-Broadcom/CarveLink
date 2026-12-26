import json
from pathlib import Path
import pytest
import carvelink as c
import bridge
from test_bridge import host,load_job,call,HOST
from lupa import LuaRuntime

def test_rollback(host):
    host.main("")
    key=c.cabinet(24,30,12)["project"]
    c.stage_sheet(key,1)
    host.fail_after=3
    assert not host.main("")
    assert all(host.layers[i].IsEmpty for i in range(1,len(host.layers)+1))
    assert c.inspect_job()["blank"]
    report=call("support_report")
    assert "host error" in str(report) and "rolled back" in str(report)
    assert str(c.home) not in str(report)

def test_switch_jobs(host):
    first=load_job(host)
    lua=LuaRuntime()
    lua.execute(HOST.replace('"id"..n','"obj"..n'))
    lua.execute(Path("CarveLink.lua").read_text())
    second=load_job(lua.globals())
    assert first!=second
    host.main("")
    assert c.inspect_job()["sheet_key"]==first+"S1"
    assert len(call("tracked_imports"))==2
    call("undo_import",project=first,sheet=1,confirmed=True)
    assert host.main("")
    lua.globals().main("")
    assert c.inspect_job()["sheet_key"]==second+"S1"

def test_maintenance(host,tmp_path,monkeypatch):
    import installer,sys
    from tkinter import messagebox
    monkeypatch.setenv("PUBLIC",str(tmp_path))
    monkeypatch.setenv("USERPROFILE",str(tmp_path))
    config=tmp_path/".codex/config.toml"
    config.parent.mkdir()
    config.write_text("[other]\nactive=true\n")
    original=config.read_bytes()
    monkeypatch.setattr(messagebox,"askyesno",lambda *_:True)
    monkeypatch.setattr(messagebox,"showinfo",lambda *_:None)
    exe=tmp_path/"test.exe"
    monkeypatch.setattr(sys,"executable",str(exe))
    for data in [b"first",b"second"]:
        exe.write_bytes(data)
        monkeypatch.setattr(sys,"argv",[str(exe)])
        installer.setup(c.home)
        assert (c.home/"CarveLink.exe").read_bytes()==data
        assert call("diagnostics")["codex_config"]
    monkeypatch.setattr(sys,"argv",[str(exe),"--rollback"])
    installer.setup(c.home)
    assert (c.home/"CarveLink.exe").read_bytes()==b"first"
    monkeypatch.setattr(sys,"argv",[str(exe),"--uninstall"])
    installer.setup(c.home)
    assert not (c.home/"CarveLink.exe").exists() and config.read_bytes()==original

def test_update_cache(host,monkeypatch):
    import urllib.request,io
    requests=[]
    def fake(url,**kw):
        requests.append(url)
        return io.BytesIO(b'[{"tag_name":"v0.10.0-alpha"},{"tag_name":"v0.3.0-alpha"}]')
    monkeypatch.setattr(urllib.request,"urlopen",fake)
    assert call("check_updates",automatic=True)["available"]
    call("diagnostics")
    assert len(requests)==1
    call("check_updates",automatic=False)
    assert not call("diagnostics")["updates"]["automatic"]
def test_raw_host_uuid(host):
    lua=LuaRuntime()
    lua.execute(HOST.replace('s.Id={AsString=function() return "id"..n end}', 's.Id=n')+"""
    function luaUUID() return {SetId=function(self,value) self.n=value end,
        AsString=function(self) return "id"..self.n end} end
    """)
    lua.execute(Path("CarveLink.lua").read_text())
    g=lua.globals()
    key=load_job(g)
    g.pick("DADO")
    g.main("")
    c.stage_pocket(.25)
    assert g.main(""),g.last
