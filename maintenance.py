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
    if not isinstance(info,dict) or type(info.get("automatic")) is not bool:
        info={"automatic":False}
    if type(info.get("checked",0)) not in (int,float) or not 0<=info.get("checked",0)<=time.time()+60:
        info.pop("checked",None)
    def parts(v): return (*map(int,v.split("-")[0].split(".")),"-" not in v)
    if info.get("version")!=version:
        latest=info.get("latest")
        info["version"]=version
        info["available"]=parts(latest)>parts(version) if isinstance(latest,str) and re.fullmatch(r"\d{1,6}\.\d{1,6}\.\d{1,6}(-alpha)?",latest) else None
    if automatic is not None: info["automatic"]=automatic
    if force or info["automatic"] and time.time()-info.get("checked",0)>86400:
        info["checked"]=time.time()
        try:
            with urllib.request.urlopen(URL,timeout=4) as stream:
                records=json.loads(stream.read(2000000))
            versions=[r["tag_name"].lstrip("v") for r in records if not r.get("draft") and
                      re.fullmatch(r"v?\d+\.\d+\.\d+(-alpha)?",r.get("tag_name",""))]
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
    def sync_project(project:str,filename:str,sheet:int=1,review_id:str|None=None)->dict:
        """Review a VCarve SVG/DXF export from Inbox in original part order. Repeat with the review ID for a new revision. Outside shapes only."""
        import hashlib
        from design import save
        from checks import check,OUT,bounds
        from vectors import read
        w,h,t,pages,i,ops,notes,d=c.details(project,sheet)
        if any(m["op"]!=OUT for m in ops[i]):
            raise ValueError("An export cannot verify feature operation depths. Keep the original recipe or import separate artwork.")
        if not re.fullmatch(r'[^\\/:*?"<>|\x00-\x1f]+\.(svg|dxf)',filename,re.I):
            raise ValueError("Give the plain SVG or DXF filename in Inbox")
        folder=(c.projects/"Inbox").resolve()
        path=(folder/filename).resolve()
        if path.parent!=folder or not path.is_file(): raise ValueError("Export the selected sheet to an Inbox file first")
        geometry=read(path,w,h,strict_size=True)
        if len(geometry)!=len(pages[i]): raise ValueError("Export every outside vector exactly once, in original order")
        revised=[(name,pts) for (name,_),pts in zip(pages[i],geometry)]
        check(revised,ops[i],w,h,t,d or .25)
        token=hashlib.sha256(json.dumps([project,sheet,w,h,t,pages,ops,d,notes,revised]).encode()).hexdigest()[:24]
        changes=[dict(index=k,name=name,before=bounds(old),after=bounds(new))
                 for k,((name,old),(_,new)) in enumerate(zip(pages[i],revised),1)
                 if json.dumps(old)!=json.dumps(new)]
        if review_id is None:
            return dict(review_id=token,changed=[r["index"] for r in changes],parts=changes,
                        warning="Confirm vector order, dimensions and placement. Assembly recipes do not change.")
        if review_id!=token: raise ValueError("Drawing or project changed. Review the current export again.")
        pages[i]=revised
        result=save(c.projects,pages,w,h,t,notes+f" Synced from {project} sheet {sheet}. Verify original assembly notes.",ops,d or .25)
        write_atomic(c.projects/result["project"]/"revision.json",json.dumps(dict(parent=project,sheet=sheet,review_id=token)).encode())
        return dict(result,parent=project)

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
