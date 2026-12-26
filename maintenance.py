"""Local troubleshooting and optional read-only GitHub release checks."""
import json
import re
import time
import urllib.request
from installer import write_atomic

URL="https://api.github.com/repos/McQuitty-Broadcom/CarveLink/releases"

def updates(home,version,automatic=None,force=False):
    path=home/"updates.json"
    try: info=json.loads(path.read_text())
    except (OSError,ValueError): info={"automatic":False}
    if automatic is not None: info["automatic"]=automatic
    if force or info["automatic"] and time.time()-info.get("checked",0)>86400:
        info["checked"]=time.time()
        try:
            with urllib.request.urlopen(URL,timeout=4) as stream:
                records=json.loads(stream.read(2000000))
            versions=[r["tag_name"].lstrip("v") for r in records if not r.get("draft") and
                      re.fullmatch(r"v?\d+\.\d+\.\d+(-alpha)?",r.get("tag_name",""))]
            def parts(v): return (*map(int,v.split("-")[0].split(".")),"-" not in v)
            info["latest"]=max(versions,key=parts)
            info["available"]=parts(info["latest"])>parts(version)
            info["status"]="checked"
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            info.update(status="unavailable",available=None)
        info["version"]=version
        write_atomic(path,json.dumps(info).encode())
    elif automatic is not None:
        write_atomic(path,json.dumps(info).encode())
    return info

def register(c):
    @c.app.tool()
    def check_updates(automatic:bool|None=None)->dict:
        """Check GitHub releases. Set automatic=true for daily checks on diagnostics. No downloads or installs."""
        return updates(c.home,c.bridge.VERSION,automatic,automatic is not False)

    @c.app.tool()
    def tracked_imports()->list[dict]:
        """Local import records, including closed drawings. Run the gadget to refresh the current one."""
        result=[]
        for f in c.home.glob("import-*.txt"):
            with f.open() as stream:
                key,*stock=stream.readline().split()
                result.append(dict(sheet_key=key,record=f.stem,modified=f.stat().st_mtime,vectors=sum(1 for _ in stream)))
        return sorted(result,key=lambda r:-r["modified"])[:100]

    @c.app.tool()
    def support_report()->dict:
        """Local diagnostics and recent host errors. Review before sharing."""
        logs=sorted(c.home.glob("error-*.txt"),key=lambda p:-p.stat().st_mtime)[:20]
        return dict(diagnostics=c.bridge.diagnostics(c),errors=[
            dict(time=p.stat().st_mtime,message=re.sub(r"[A-Za-z]:[\\/].*?\.lua","gadget",p.read_text(errors="replace")[:1024]))
            for p in logs])
