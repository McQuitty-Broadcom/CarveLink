import bridge
"""Interactive, per-user install. Only installer-owned paths may be restored."""
import json
import os
import hashlib
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

def entry(exe):
    return '\n[mcp_servers.carvelink]\ncommand = '+json.dumps(str(exe))+'\nargs = ["--stdio"]\n'

def write_atomic(path,data):
    path.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(data)
    try:
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)

def transaction(files):
    originals={p:p.read_bytes() if p.exists() else None for p in files}
    done=[]
    try:
        for path,content in files.items():
            if content is None: path.unlink(missing_ok=True)
            else: write_atomic(path,content)
            done.append(path)
    except Exception:
        for path in reversed(done):
            if originals[path] is None: path.unlink(missing_ok=True)
            else: write_atomic(path,originals[path])
        raise
    return originals

def config_change(data,exe,remove=False):
    bom=b"\xef\xbb\xbf" if data.startswith(b"\xef\xbb\xbf") else b""
    text=data[len(bom):].decode("utf-8")
    block=entry(exe)
    doc=tomllib.loads(text)
    if remove:
        server=doc.get("mcp_servers",{}).get("carvelink")
        if server!={"command":str(exe),"args":["--stdio"]} or text.count(block)!=1: return data
        candidate=text.replace(block,"",1)
        del doc["mcp_servers"]["carvelink"]
        if not doc["mcp_servers"]: del doc["mcp_servers"]
        parsed=tomllib.loads(candidate)
        if parsed.get("mcp_servers")=={}: del parsed["mcp_servers"]
        if parsed!=doc: return data
        text=candidate
    else:
        if "carvelink" in doc.get("mcp_servers",{}): return data
        text+=block
    tomllib.loads(text)
    return bom+text.encode("utf-8")

def checksum(data):
    return hashlib.sha256(data).hexdigest()

def with_backup(changes,backup,paths):
    # Record only paths actually included in this upgrade, including absent originals.
    manifest={}
    records={}
    for i,p in enumerate(paths):
        if p not in changes: continue
        old=p.read_bytes() if p.is_file() else None
        records[backup/str(i)]=old
        manifest[str(i)]=[checksum(old) if old is not None else None,checksum(changes[p])]
    records[backup/"ready"]=json.dumps(manifest).encode()
    return records|changes

def restore_backup(backup,paths):
    raw=(backup/"ready").read_text()
    if not raw.startswith("{"):
        raise ValueError("Legacy backup lacks file checks. Reinstall the previous ZIP instead.")
    manifest=json.loads(raw)
    changes={}
    if "0" not in manifest: raise ValueError("Incomplete server backup")
    for i,p in enumerate(paths):
        if str(i) not in manifest: continue
        previous,installed=manifest[str(i)]
        data=(backup/str(i)).read_bytes() if previous is not None else None
        if data is not None and checksum(data)!=previous: raise ValueError("Damaged backup")
        current=p.read_bytes() if p.is_file() else None
        if current==data: continue
        if current is None or checksum(current)!=installed:
            raise ValueError(f"{p.name} was modified after installation. Review it before rollback.")
        changes[p]=data
    transaction(changes)

def setup(home):
    import io
    from tkinter import messagebox as ui
    exe=home/"CarveLink.exe"
    gadget=bridge.gadget_location()
    config=Path.home()/".codex/config.toml"
    src=Path(__file__).with_name("CarveLink.lua").read_bytes()
    running=Path(sys.executable)
    local=[exe,home/"CarveLink.vgadget",home/"client.json",home/"codex.toml"]
    backup=home/"previous"
    paths=local+[gadget]
    if any((home/n).exists() for n in (*bridge.LEGACY,bridge.PENDING,bridge.RUNNING)):
        raise ValueError("Apply or cancel pending requests with the current server before maintenance.")
    if len(sys.argv)>1 and sys.argv[1] in ("--rollback","--uninstall"):
        if running==exe: raise ValueError("Run maintenance from the extracted download, with MCP clients closed.")
        if sys.argv[1]=="--rollback":
            if not (backup/"ready").exists(): raise ValueError("No previous install saved")
            if not ui.askyesno("CarveLink","Restore the previous program and gadget? Projects and MCP settings stay in place."): return
            restore_backup(backup,paths)
        else:
            if not ui.askyesno("CarveLink","Remove the installed server, CarveLink client snippets, matching public gadget and exact Codex snippet? Projects and backups remain."): return
            changes={p:None for p in local if p.is_file()}
            if gadget.exists() and gadget.read_bytes()==src: changes[gadget]=None
            if config.exists():
                old=config.read_bytes()
                new=config_change(old,exe,True)
                if new!=old: changes[config]=new
            transaction(changes)
        ui.showinfo("CarveLink","Maintenance complete. Check client configuration and restart VCarve.")
        return
    mode="Upgrade or repair" if exe.exists() else "Install"
    if not ui.askyesno("CarveLink 0.7.1 alpha",f"{mode} for this user? Close running MCP clients first.\n{home}\nThe new server needs the matching 0.6.0 gadget."): return
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("CarveLink/CarveLink.lua",src)
    client={"mcpServers":{"carvelink":{"command":str(exe),"args":["--stdio"]}}}
    files={local[1]:buf.getvalue(),local[2]:json.dumps(client,indent=2).encode(),local[3]:entry(exe).encode()}
    if running!=exe: files[exe]=running.read_bytes()
    if ui.askyesno("VCarve Pro 12.5",f"Install or replace the public CarveLink gadget?\n{gadget}"):
        files[gadget]=src
    if config.exists() and ui.askyesno("Codex","Register CarveLink if missing from the existing Codex configuration?"):
        old=config.read_bytes()
        new=config_change(old,exe)
        if new!=old: files[config]=new
    def apply(changes):
        if exe.exists() and running!=exe:
            changes=with_backup(changes,backup,paths)
        transaction(changes)
    try:
        apply(files)
    except PermissionError:
        if not ui.askyesno("Protected files","Install the local files only? You will need to install the gadget and configure your client manually."): return
        apply({p:d for p,d in files.items() if p in local})
    if any(p.read_bytes()!=files[p] for p in local if p in files):
        raise ValueError("Installed files differ from the package. Close clients and retry the upgrade.")
    tips=[]
    if not gadget.exists() or gadget.read_bytes()!=src: tips.append("Install CarveLink.vgadget from the ZIP before use.")
    if config not in files: tips.append("Check client settings against client.json or codex.toml.")
    ui.showinfo("CarveLink", "\n".join(tips+[f"Files in {home}. Restart VCarve and your MCP client. Run diagnostics."]))
