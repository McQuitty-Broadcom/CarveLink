import time, uuid, os, re, sqlite3, sys, json, shutil, tempfile
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from design import Part, positive, case, nest, save

home=Path(os.environ["LOCALAPPDATA"])/"CarveLink"
projects=Path.home()/"Documents"/"CarveLink Projects"
app=FastMCP("CarveLink")

@app.tool()
def cabinet(width:float,height:float,depth:float,thickness:float=.75,shelves:int=1,
            sheet_width:float=48,sheet_height:float=96,gap:float=.75)->dict:
    """Design an open-front plywood cabinet, dimensions in inches, with applied back."""
    panels=case(width,height,depth,thickness,shelves)
    clear=(height-(2+shelves)*thickness)/(1+shelves)
    notes=f"""Outside {width} x {height} x {depth} inches. Use butt joints.
Dry fit the top and bottom between full-height sides, flush at the ends.
Fit {shelves} fixed shelves with {clear:.4f} inches clear per opening.
Predrill and fasten through the sides. Check diagonals and square the case.
Attach the full-size back over the rear edges. Check mounting separately."""
    return save(projects,nest(panels,sheet_width,sheet_height,gap),sheet_width,sheet_height,thickness,notes)

@app.tool()
def panel_layout(parts:list[Part],width:float=48,height:float=96,thickness:float=.75,gap:float=.75)->dict:
    """Nest furniture panels without rotation across sheets. Inches, alphanumeric part names."""
    return save(projects,nest(parts,width,height,gap),width,height,thickness)

@app.tool()
def draw(polygons:list[list[tuple[float,float]]],width:float,height:float,thickness:float)->dict:
    """Create closed straight-sided vectors in inches. First point need not be repeated."""
    if not 1<=len(polygons)<=2000: raise ValueError("Supply 1-2000 shapes")
    return save(projects,[[(f"Shape{i}",p) for i,p in enumerate(polygons)]],width,height,thickness)

def details(project,sheet):
    from checks import defaults
    if not re.fullmatch("[a-f0-9]{16}",project): raise ValueError("Unknown project")
    folder=projects/project
    w,h,t,pages,*extra=json.loads((folder/"plan.json").read_text())
    positive(w,h,t)
    if not extra:
        notes=(folder/"assembly.txt").read_text().partition("\n")[2]
        extra=[[defaults(page) for page in pages],notes,None]
    if not 1<=sheet<=len(pages): raise ValueError("Unknown sheet")
    if len(extra)!=3 or len(extra[0])!=len(pages): raise ValueError("Invalid project")
    for page,meta in zip(pages,extra[0]):
        if len(page)!=len(meta) or any(not re.fullmatch("[a-zA-Z0-9]{1,32}",name) for name,_ in page):
            raise ValueError("Invalid project parts")
    return w,h,t,pages,sheet-1,*extra

def plan(project,sheet):
    return details(project,sheet)[:5]

@app.tool()
def move_part(project:str,sheet:int,index:int,dx:float,dy:float)->dict:
    """Translate a 1-based part by inches in a new project copy. Check overlaps in the preview."""
    w,h,t,pages,i,ops,notes,d=details(project,sheet)
    if not 1<=index<=len(pages[i]) or ops[i][index-1]["op"]!="PROFILE_OUTSIDE":
        raise ValueError("Move the parent part")
    for j,((name,pts),m) in enumerate(zip(pages[i],ops[i])):
        if j==index-1 or m.get("parent")==index:
            pages[i][j]=(name,[(x+dx,y+dy) for x,y in pts])
    return save(projects,pages,w,h,t,notes,ops,d or .25)

@app.tool()
def stage_sheet(project:str,sheet:int,cutter_diameter:float|None=None)->str:
    """Queue a validated sheet for 10 minutes. Requires matching 0.3 gadget and empty lower-left job."""
    from checks import check
    w,h,t,pages,i,ops,_,d=details(project,sheet)
    check(pages[i],ops[i],w,h,t,cutter_diameter if cutter_diameter is not None else (d or .25))
    rows=[f"{project}S{sheet} {w:.6f} {h:.6f} {t:.6f} {len(pages[i])}"]
    for (_,pts),m in zip(pages[i],ops[i]):
        if pts[0]==pts[-1]: pts=pts[:-1]
        rows.append(m["op"]+" "+" ".join(f"{x:.6f},{y:.6f}" for x,y in pts+[pts[0]]))
    queue_text("\n".join(rows))
    return f"Preview {projects/project}/overview.html. Run CarveLink 0.3 on a blank {w} x {h} x {t} inch sheet within 10 minutes."

@app.tool()
def queue_status()->str:
    """Read the pending sheet identifier and stock dimensions."""
    p=home/"pending-v3.txt"
    if not p.exists(): return "Idle"
    header=p.read_text().splitlines()[0]
    return ("Expired - cancel_pending: " if time.time()>int(header.split()[0]) else "")+header.split(" ",2)[2]

@app.tool()
def cancel_pending()->str:
    """Discard the unapplied queue entry. Keeps all project files."""
    (home/"pending-v3.txt").unlink(missing_ok=True)
    return "Idle"

@app.tool()
def tools()->list[dict]:
    """Read VCarve Pro 12.5 tool geometries. Codes and diameters use native database units."""
    path=Path(os.environ["PROGRAMDATA"])/"Vectric/VCarve Pro/V12.5/ToolDatabase/tools.vtdb"
    if not path.is_file(): return []
    db=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)
    try:
        db.row_factory=sqlite3.Row
        return [dict(row) for row in db.execute("SELECT id,tool_type,units,diameter,num_flutes FROM tool_geometry LIMIT 500")]
    finally: db.close()

@app.tool()
def import_drawing(filename:str,width:float,height:float,thickness:float)->dict:
    """Import from Documents/CarveLink Projects/Inbox. DXF closed straight polylines in inches or SVG polygons/rectangles scaled to stock viewBox."""
    from vectors import read
    folder=projects/"Inbox"
    folder.mkdir(parents=True,exist_ok=True)
    path=(folder/filename).resolve()
    if path.parent!=folder.resolve(): raise ValueError("Use an Inbox file")
    return draw(read(path,width,height),width,height,thickness)

@app.tool()
def preview_profile(project:str,sheet:int,cutter_diameter:float=.25)->dict:
    """Outside profile centerlines only. Checks part clearance. No fixture simulation, feeds, Z motion, tabs or machine output."""
    from vectors import offset
    positive(cutter_diameter)
    w,h,t,pages,i=plan(project,sheet)
    from checks import check,OUT
    meta=details(project,sheet)[5][i]
    counts=check(pages[i],meta,w,h,t,cutter_diameter)
    paths=offset([obj for obj,m in zip(pages[i],meta) if m["op"]==OUT],cutter_diameter,w,h)
    path=projects/project/f"profile-{sheet}.html"
    svg=f'<svg viewBox="0 0 {w} {h}" style="width:95vw;height:85vh">'
    for color,items in [("#1a333e",[pts for _,pts in pages[i]]),("#dc511e",paths)]:
        for pts in items:
            xy=" ".join(f"{x},{h-y}" for x,y in pts)
            svg+=f'<polygon points="{xy}" fill="none" stroke="{color}" stroke-width=".04"/>'
    path.write_text("<h2>Outside profiles | orange cutter centerlines</h2>Preview only. Verify clearances in VCarve."+svg+"</svg>")
    return {"preview":str(path),"contours":len(paths),"operations":counts}



@app.tool()
def door_cabinet(width:float,height:float,depth:float,shelves:int=1,thickness:float=.75,
                  reveal:float=.125,sheet_width:float=48,sheet_height:float=96,gap:float=.75)->dict:
    """Two slab doors on a frameless case. Depth excludes doors. Inches."""
    from cabinetry import doors
    panels,notes=doors(width,height,depth,thickness,shelves,reveal)
    return save(projects,nest(panels,sheet_width,sheet_height,gap),sheet_width,sheet_height,thickness,notes)

@app.tool()
def drawer_cabinet(width:float,height:float,depth:float,front_heights:list[float],
                    thickness:float=.75,box_thickness:float=.5,slide_length:float=18,
                    clearance_each_side:float=.5,reveal:float=.125,sheet_width:float=48,
                    sheet_height:float=96,gap:float=.75)->dict:
    """Frameless case with overlay drawer faces. Top-down heights plus all reveals equal case height. Depth excludes faces. Inches."""
    from cabinetry import drawers
    panels,boxes,notes=drawers(width,height,depth,thickness,front_heights,box_thickness,
                               slide_length,clearance_each_side,reveal)
    body=nest(panels,sheet_width,sheet_height,gap)
    insides=nest(boxes,sheet_width,sheet_height,gap)
    return {"case":save(projects,body,sheet_width,sheet_height,thickness,notes),
            "boxes":save(projects,insides,sheet_width,sheet_height,box_thickness,notes)}

@app.tool()
def inspect_job()->dict:
    """Last gadget snapshot, not a live query. Run the gadget with an empty queue to refresh."""
    report=home/"job-v3.txt"
    if not report.is_file(): return {"status":"Run Gadgets > CarveLink in an open job first"}
    size,*names=report.read_text(encoding="utf8",errors="replace").splitlines()
    w,h,t=map(float,size.split())
    extra={}
    if names and names[0].startswith("V3 "):
        _,datum,blank,count,signature=names.pop(0).split()
        extra=dict(datum_ok=datum=="1",blank=blank=="1",selected=int(count),signature=signature)
    return dict(width=w,height=h,thickness=t,units="inches",toolpaths=names,modified=report.stat().st_mtime,**extra)

def queue_text(payload):
    home.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(mode="w",dir=home,delete=False) as f:
        f.write(f"{int(time.time())+600} {uuid.uuid4().hex} {payload.strip()}\n")
    try: os.rename(f.name,home/"pending-v3.txt")
    except FileExistsError:
        os.unlink(f.name)
        raise ValueError("Apply the pending sheet or cancel it first")

@app.tool()
def stage_profile(side:str,depth_inches:float)->str:
    """Queue a partial-depth VCarve profile on manually selected vectors. Requires local tool selection. No export."""
    side=side.upper()
    if side not in ("ON","OUTSIDE","INSIDE"): raise ValueError("Use ON, OUTSIDE or INSIDE")
    positive(depth_inches)
    if depth_inches<.0001 or depth_inches>1: raise ValueError("Choose a partial depth between .0001 and 1 inch")
    queue_cut("PROFILE",side,depth_inches)
    return "Run CarveLink on the inspected selection and choose an end mill. Review in VCarve."

def queue_cut(kind,mode,depth,diameter=0):
    job=inspect_job()
    if not job.get("datum_ok") or not job.get("selected") or not -2<=time.time()-job["modified"]<=600:
        raise ValueError("Select vectors and inspect with CarveLink 0.3 on an idle queue first")
    if not .0001<=depth<job["thickness"] or round(depth,6)>=job["thickness"]:
        raise ValueError("Choose a blind depth below measured thickness")
    queue_text(f"{kind} {mode} {depth:.6f} {diameter:.6f} {job['signature']}")

@app.tool()
def stage_pocket(depth_inches:float,cutter_diameter:float=.25)->str:
    """Experimental blind pocket request on inspected selected vectors. Choose matching end mill locally."""
    positive(cutter_diameter)
    queue_cut("POCKET","INSIDE",depth_inches,cutter_diameter)
    return "Select matching end mill in gadget and verify pocket simulation"

@app.tool()
def stage_drilling(depth_mm:float=10,diameter_mm:float=5)->str:
    """Experimental drilling request on inspected hole outlines. Choose matching drill locally."""
    positive(diameter_mm)
    queue_cut("DRILL","ON",depth_mm/25.4,diameter_mm/25.4)
    return "Choose matching drill in gadget and verify depth including drill tip"

@app.tool()
def sheet_parts(project:str,sheet:int)->dict:
    """Return stock, part names, lower-left positions and bounding box sizes in inches."""
    w,h,t,pages,i=plan(project,sheet)
    meta=details(project,sheet)[5][i]
    parts=[]
    for idx,(name,pts) in enumerate(pages[i],1):
        x,y=zip(*pts)
        parts.append(dict(index=idx,name=name,**meta[idx-1],x=min(x),y=min(y),width=max(x)-min(x),height=max(y)-min(y)))
    return dict(width=w,height=h,thickness=t,total=len(pages),parts=parts)



def setup():
    from installer import setup as install
    install(home)

import shop
shop.register(sys.modules[__name__])

if __name__=="__main__":
    if getattr(sys,"frozen",False) and (len(sys.argv)==1 or sys.argv[1] in ("--uninstall","--rollback")):
        try: setup()
        except Exception as exc:
            from tkinter import messagebox
            messagebox.showerror("CarveLink",str(exc))
    else:
        # Keep the launcher's streams alive when the SDK closes its wrappers.
        original = sys.stdin, sys.stdout
        sys.stdin = open(os.dup(original[0].fileno()), "r", encoding="utf-8")
        sys.stdout = open(os.dup(original[1].fileno()), "w", encoding="utf-8")
        try:
            app.run(transport="stdio")
        finally:
            sys.stdin, sys.stdout = original


