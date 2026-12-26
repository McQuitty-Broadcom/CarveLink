import os, re, sqlite3, sys, json, shutil, tempfile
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

def plan(project,sheet):
    if not re.fullmatch("[a-f0-9]{16}",project): raise ValueError("Unknown project")
    w,h,t,pages=json.loads((projects/project/"plan.json").read_text())
    if not 1<=sheet<=len(pages): raise ValueError("Unknown sheet")
    return w,h,t,pages,sheet-1

@app.tool()
def move_part(project:str,sheet:int,index:int,dx:float,dy:float)->dict:
    """Translate a 1-based part by inches in a new project copy. Check overlaps in the preview."""
    w,h,t,pages,i=plan(project,sheet)
    if not 1<=index<=len(pages[i]): raise ValueError("Unknown part")
    name,pts=pages[i][index-1]
    pages[i][index-1]=(name,[(x+dx,y+dy) for x,y in pts])
    return save(projects,pages,w,h,t)

@app.tool()
def stage_sheet(project:str,sheet:int)->str:
    """Queue a drawing for manual application via Gadgets > CarveLink on an empty lower-left-origin sheet."""
    w,h,t,pages,i=plan(project,sheet)
    rows=[f"{project}S{sheet} {w:.6f} {h:.6f} {t:.6f}"]
    for _,pts in pages[i]:
        rows.append(" ".join(f"{x:.6f},{y:.6f}" for x,y in pts+[pts[0]]))
    queue_text("\n".join(rows)+"\n")
    return f"Run CarveLink on a blank {w} x {h} x {t} inch sheet. Preview {projects/project}/{sheet}.svg first."

@app.tool()
def queue_status()->str:
    """Read the pending sheet identifier and stock dimensions."""
    p=home/"pending.txt"
    return p.read_text().splitlines()[0] if p.exists() else "Idle"

@app.tool()
def cancel_pending()->str:
    """Discard the unapplied queue entry. Keeps all project files."""
    (home/"pending.txt").unlink(missing_ok=True)
    return "Idle"

@app.tool()
def tools()->list[dict]:
    """Read VCarve Pro 12.5 tool geometries. Codes and diameters use native database units."""
    path=Path(os.environ["PROGRAMDATA"])/"Vectric/VCarve Pro/V12.5/ToolDatabase/tools.vtdb"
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
    """Outside profile centerlines only. No collision check, feeds, Z motion, tabs or machine output."""
    from vectors import offset
    positive(cutter_diameter)
    w,h,t,pages,i=plan(project,sheet)
    paths=offset(pages[i],cutter_diameter,w,h)
    path=projects/project/f"profile-{sheet}.html"
    svg=f'<svg viewBox="0 0 {w} {h}" style="width:95vw;height:85vh">'
    for color,items in [("#1a333e",[pts for _,pts in pages[i]]),("#dc511e",paths)]:
        for pts in items:
            xy=" ".join(f"{x},{h-y}" for x,y in pts)
            svg+=f'<polygon points="{xy}" fill="none" stroke="{color}" stroke-width=".04"/>'
    path.write_text("<h2>Outside profiles | orange cutter centerlines</h2>Preview only. Verify clearances in VCarve."+svg+"</svg>")
    return {"preview":str(path),"contours":len(paths)}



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
    report=home/"job.txt"
    if not report.is_file(): return {"status":"Run Gadgets > CarveLink in an open job first"}
    size,*names=report.read_text(encoding="utf8",errors="replace").splitlines()
    w,h,t=map(float,size.split())
    return dict(width=w,height=h,thickness=t,units="inches",toolpaths=names,modified=report.stat().st_mtime)

def queue_text(payload):
    home.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(mode="w",dir=home,delete=False) as f:
        f.write(payload)
    try: os.rename(f.name,home/"pending.txt")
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
    queue_text(f"PROFILE {side} {depth_inches:.6f}\n")
    return "Select intended vectors, run CarveLink and choose an end mill. Review in VCarve."

@app.tool()
def sheet_parts(project:str,sheet:int)->dict:
    """Return stock, part names, lower-left positions and bounding box sizes in inches."""
    w,h,t,pages,i=plan(project,sheet)
    parts=[]
    for idx,(name,pts) in enumerate(pages[i],1):
        x,y=zip(*pts)
        parts.append(dict(index=idx,name=name,x=min(x),y=min(y),width=max(x)-min(x),height=max(y)-min(y)))
    return dict(width=w,height=h,thickness=t,total=len(pages),parts=parts)



def setup():
    from tkinter import messagebox
    if not messagebox.askyesno("CarveLink setup","Install CarveLink for this user and add the VCarve Pro 12.5 gadget to Public Documents?"): return
    home.mkdir(parents=True,exist_ok=True)
    exe=home/"CarveLink.exe"
    if Path(sys.executable)!=exe: shutil.copy2(sys.executable,exe)
    gadget=Path(os.environ["PUBLIC"])/"Documents/Vectric Files/Gadgets/VCarve Pro V12.5/CarveLink"
    import zipfile
    source=Path(__file__).with_name("CarveLink.lua")
    with zipfile.ZipFile(home/"CarveLink.vgadget","w",zipfile.ZIP_DEFLATED) as z:
        z.write(source,"CarveLink/CarveLink.lua")
    try:
        gadget.mkdir(parents=True,exist_ok=True)
        target=gadget/"CarveLink.lua"
        if not target.exists() or messagebox.askyesno("CarveLink","Replace the existing CarveLink gadget?"):
            shutil.copyfile(source,target)
    except PermissionError:
        messagebox.showwarning("CarveLink",f"Use Gadgets > Install New Gadget with {home}/CarveLink.vgadget")
    (home/"client.json").write_text(json.dumps({"mcpServers":{"carvelink":{"command":str(exe),"args":["--stdio"]}}},indent=2))
    (home/"codex.toml").write_text('\n[mcp_servers.carvelink]\ncommand = '+json.dumps(str(exe))+'\nargs = ["--stdio"]\n')
    config=Path.home()/".codex/config.toml"
    if config.exists() and "carvelink" not in config.read_text(encoding="utf-8").lower() and messagebox.askyesno("CarveLink","Add CarveLink to Codex?"):
        import tomllib
        entry='\n[mcp_servers.carvelink]\ncommand = '+json.dumps(str(exe))+'\nargs = ["--stdio"]\n'
        tomllib.loads(config.read_text(encoding="utf-8")+entry)
        try:
            with config.open("a",encoding="utf-8") as f: f.write(entry)
        except PermissionError:
            messagebox.showwarning("CarveLink",f"Codex configuration is protected. Use the entry in {home}/codex.toml.")
    messagebox.showinfo("CarveLink",f"Restart VCarve and your client. Other clients can use {home}/client.json")

if __name__=="__main__":
    if getattr(sys,"frozen",False) and len(sys.argv)==1:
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


