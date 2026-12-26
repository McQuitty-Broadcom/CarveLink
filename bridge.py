"""Versioned interchange for the local gadget. All lengths here are inches."""
import os
import re
import sys
import time
import tomllib
from pathlib import Path
from math import hypot, isfinite
from checks import bounds, check

VERSION="0.7.1-alpha"
PROTO="4"
PENDING=f"pending-v{PROTO}.txt"
RUNNING=f"running-v{PROTO}.txt"
SNAPSHOT=f"job-v{PROTO}.txt"
LEGACY=("pending-v31.txt","running-v31.txt","pending.txt","pending-v3.txt")
PIN="SHELF_PIN_5MM"
PROFILE="PROFILE_OUTSIDE"
DRILLS={PIN,"DOWEL","PILOT"}
POCKETS={"MORTISE","DADO","RABBET","HINGE_35MM"}

def read_job(home):
    path=home/SNAPSHOT
    if not path.exists():
        return {"status":"Run Gadgets > CarveLink in an open job first"}
    try:
        with path.open(encoding="utf8",errors="replace") as f:
            modified=os.fstat(f.fileno()).st_mtime
            size,head,*rows=f.read().splitlines()
        w,h,t=map(float,size.split())
        version,datum,blank,count,sig,key=head.split()
        if version!="V"+PROTO or not sig.isdigit() or not all(isfinite(v) and v>0 for v in (w,h,t)):
            raise ValueError
        n=int(count)
        if not 0<=n<=len(rows): raise ValueError
        selection=[]
        for row in rows[:n]:
            op,depth,dia=row.split()
            selection.append(dict(layer=op,depth=float(depth),diameter=float(dia)))
        return dict(width=w,height=h,thickness=t,units="inches",toolpaths=rows[n:],modified=modified,
                    datum_ok=datum=="1",blank=blank=="1",selected=n,signature=sig,
                    sheet_key=key,selection=selection)
    except (OSError,ValueError) as exc:
        raise ValueError("Incomplete job snapshot. Inspect again.") from exc

def require_job(job,stock=None):
    if not job.get("datum_ok") or not -2<=time.time()-job.get("modified",0)<=600:
        raise ValueError("Inspect a flat lower-left job with zero offset first")
    if stock is not None:
        if not job["blank"] or job["selected"] or job["toolpaths"]:
            raise ValueError("Inspect a blank job first")
        if any(abs(job[k]-v)>.0001 for k,v in zip(("width","height","thickness"),stock)):
            raise ValueError("Sheet mismatch")

def project_cutter(saved,requested):
    cutter=requested if requested is not None else (saved if saved is not None else .25)
    if not 0<cutter<=1000 or (saved is not None and round(saved,6)!=round(cutter,6)):
        raise ValueError("Use the project cutter or regenerate the project")
    return saved if saved is not None else cutter

def prepare(c,project,sheet,diameter=None):
    w,h,t,pages,i,ops,_,d=c.details(project,sheet)
    cutter=project_cutter(d,diameter)
    check(pages[i],ops[i],w,h,t,cutter)
    rows=[]
    for (_,pts),m in zip(pages[i],ops[i]):
        op=m["op"]
        if pts[0]==pts[-1]: pts=pts[:-1]
        depth=m.get("depth",0)
        dia=cutter
        if op in DRILLS:
            x,y,r,u=bounds(pts)
            dia=5/25.4 if op==PIN else r-x
            if len(pts)!=48 or any(abs(hypot(a-(x+r)/2,b-(y+u)/2)-dia/2)>.000002 for a,b in pts):
                raise ValueError("Invalid drill outline")
        elif op=="HINGE_35MM" and cutter>=35/25.4:
            raise ValueError("Hinge cutter too large")
        if round(dia,6)<=0 or (op!=PROFILE and not 0<round(depth,6)<round(t,6)):
            raise ValueError("Invalid operation dimensions")
        coords=" ".join(f"{x:.6f},{y:.6f}" for x,y in pts+[pts[0]])
        rows.append(f"{op} {depth:.6f} {dia:.6f} {coords}")
    return (w,h,t),rows

def stage_sheet(c,project,sheet,diameter):
    stock,rows=prepare(c,project,sheet,diameter)
    job=c.inspect_job()
    require_job(job,stock)
    w,h,t=stock
    header=f"SHEET {project}S{sheet} {w:.6f} {h:.6f} {t:.6f} {len(rows)} {job['signature']}"
    c.queue_text("\n".join([header,*rows]))
    return f"Review {c.projects/project}/overview.html. Run the matching gadget within ten minutes."

def stage_cut(c,kind,side,depth,dia):
    job=c.inspect_job()
    require_job(job)
    if not .0001<=depth<job["thickness"] or round(depth,6)>=job["thickness"]:
        raise ValueError("Choose a blind depth below measured thickness")
    if not job.get("selection") or job["sheet_key"]=="-":
        raise ValueError("Inspect selected CarveLink vectors first")
    for item in job["selection"]:
        layer=item["layer"]
        if (kind=="PROFILE" and (layer!=PROFILE or side!="OUTSIDE")) or \
           (kind=="DRILL" and layer not in DRILLS) or (kind=="POCKET" and layer not in POCKETS):
            raise ValueError("Select matching imported operation layers")
        if kind!="PROFILE" and round(depth,6)!=item["depth"]:
            raise ValueError("Depth differs from the operation schedule")
        if dia is None: dia=item["diameter"]
        if round(dia,6)!=item["diameter"] or dia<=0:
            raise ValueError("Use the designed tool diameter")
    c.queue_text(f"{kind} {side} {depth:.6f} {dia:.6f} {job['signature']}")

def summary(path):
    with path.open(errors="replace") as f:
        raw=f.readline(512).split()
    if len(raw)<3 or not raw[0].isdigit() or not re.fullmatch("[a-f0-9]{32}",raw[1]):
        raise ValueError("Malformed request. Inspect the queue folder.")
    return dict(token=raw[1],request=" ".join(raw[2:]),expires=int(raw[0]))

def status(home):
    if (home/RUNNING).exists(): return "Running or interrupted. Check execution_history."
    if not (home/PENDING).exists(): return "Idle"
    data=summary(home/PENDING)
    return ("Expired - cancel_pending: " if time.time()>data["expires"] else "")+data["request"]

def archive(home,filename,state):
    path=home/filename
    data=summary(path)
    path.rename(home/f"{state}-{data['token']}.txt")

def register(c):
    @c.app.tool()
    def execution_history(limit:int=20)->list[dict]:
        """Recent requests including interrupted, failed or cancelled work. Inspect VCarve before restaging."""
        files=[p for p in c.home.glob("*.txt") if p.name==RUNNING or
               re.fullmatch(r"(done|failed|cancelled|interrupted)-[a-f0-9]{32}\.txt",p.name)]
        result=[]
        for path in sorted(files,key=lambda p:p.stat().st_mtime_ns,reverse=True)[:max(1,min(limit,100))]:
            data=summary(path)
            progress=c.home/f"progress-{data['token']}.txt"
            if progress.exists():
                count=progress.read_text().strip()
                if count.isdigit(): data["completed_groups"]=int(count)
            result.append(dict(data,state=path.name.split("-")[0],queued=data["expires"]-600))
        return result

    @c.app.tool()
    def acknowledge_interruption(token:str,confirmed_host_closed:bool=False)->str:
        """Archive an interrupted request only after closing VCarve and checking for partial results. Never replays it."""
        if not confirmed_host_closed or summary(c.home/RUNNING)["token"]!=token:
            raise ValueError("Confirm VCarve is closed and supply the interrupted token")
        archive(c.home,RUNNING,"interrupted")
        return "Archived. Reinspect before staging a new operation."

def common_documents():
    """Resolve Common Documents when an MCP client filters PUBLIC."""
    if os.name=="nt":
        import ctypes
        path=ctypes.create_unicode_buffer(32768)
        if ctypes.windll.shell32.SHGetFolderPathW(None,0x002e,None,0,path)==0 and path.value:
            return Path(path.value)
    return Path.home().parent/"Public"/"Documents"

def gadget_location():
    env=os.environ.get("PUBLIC")
    docs=Path(env)/"Documents" if env and Path(env).is_absolute() else common_documents()
    return docs/"Vectric Files/Gadgets/VCarve Pro V12.5/CarveLink/CarveLink.lua"

def diagnostics(c):
    gadget=gadget_location()
    public=gadget.parents[2]
    try:
        status="matched" if gadget.read_bytes()==Path(__file__).with_name("CarveLink.lua").read_bytes() else "different"
    except FileNotFoundError: status="missing"
    except OSError: status="unreadable"
    try: queue=c.queue_status()
    except (ValueError,OSError,IndexError):
        queue="Malformed or unreadable queue. Inspect the local files before continuing."
    exe=c.home/"CarveLink.exe"
    config=Path.home()/".codex/config.toml"
    try:
        entry=tomllib.loads(config.read_text(encoding="utf-8-sig"))["mcp_servers"]["carvelink"]
        valid=(entry.get("enabled",True) is True and entry.get("args")==["--stdio"] and
               Path(entry["command"]).resolve()==exe.resolve() and exe.is_file())
    except (OSError,KeyError,ValueError,TypeError,AttributeError):
        valid=False
    frozen=getattr(sys,"frozen",False)
    def same_binary():
        try:
            if not frozen or not exe.is_file(): return False
            if exe.samefile(sys.executable): return True
            with exe.open("rb") as a, open(sys.executable,"rb") as b:
                while True:
                    block=a.read(1024*1024)
                    if block!=b.read(1024*1024): return False
                    if not block: return True
        except OSError:
            return False
    match=same_binary()
    import maintenance
    return dict(updates=maintenance.updates(c.home,VERSION),version=VERSION,installed_version=VERSION if match else "unverified",
                detected_gadget_folders=[p.name for p in public.glob("*") if p.is_dir()],
                matching_gadget=status=="matched",gadget_status=status,
                installed=exe.is_file(),queue=queue,codex_config=valid,
                legacy_queue=any((c.home/n).exists() for n in LEGACY))
