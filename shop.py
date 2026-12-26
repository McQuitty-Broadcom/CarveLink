"""Shop tools registered on the same local FastMCP server."""
import json
import time
import csv
from pathlib import Path
from collections import Counter
import pyclipper as pc
from checks import OUT,check,bounds,ring
from design import positive,save,nest,Part
from joinery import build,feature,rect,pins,circle

def register(c):
    tool=c.app.tool

    @tool()
    def base_cabinet(width:float=24,height:float=34.5,depth:float=24,thickness:float=.75,
                     back:float=.25,dado_depth:float=.25,fit:float=0,shelves:int=1,
                     holes_per_row:int=0,pin_depth_mm:float=10,toe_height:float=4,toe_depth:float=3,
                     rabbet_depth:float=0,sheet_width:float=48,sheet_height:float=96,
                     cutter:float=.25,gap:float=.75)->dict:
        """Inches. Open base, fixed shelves or adjustable if holes_per_row > 0. Rabbet depth 0 gives applied back."""
        return build(c.projects,True,width,height,depth,thickness,back,dado_depth,fit,shelves,
                     holes_per_row,pin_depth_mm,toe_height,toe_depth,rabbet_depth,sheet_width,sheet_height,cutter,gap)

    @tool()
    def upper_cabinet(width:float=24,height:float=30,depth:float=12,thickness:float=.75,
                      back:float=.25,dado_depth:float=.25,fit:float=0,shelves:int=2,
                      holes_per_row:int=19,pin_depth_mm:float=10,rabbet_depth:float=0,
                      sheet_width:float=48,sheet_height:float=96,cutter:float=.25,gap:float=.75)->dict:
        """Open upper with 5 mm shelf pins. Inches except pin depth. Set holes_per_row=0 for fixed shelves."""
        return build(c.projects,False,width,height,depth,thickness,back,dado_depth,fit,shelves,
                     holes_per_row,pin_depth_mm,0,0,rabbet_depth,sheet_width,sheet_height,cutter,gap)

    @tool()
    def validate_geometry(project:str,sheet:int,cutter:float=.25)->dict:
        """Check contours, containment, overlaps, margins and outside cutter clearance in inches."""
        w,h,t,pages,i,meta,_,_=c.details(project,sheet)
        return {"operations":check(pages[i],meta[i],w,h,t,cutter),"cutter":cutter}

    @tool()
    def validate_job(project:str,sheet:int,cutter:float=.25)->dict:
        """Compare a recent blank-sheet inspection with a design. Snapshot only."""
        result=validate_geometry(project,sheet,cutter)
        w,h,t,_,_=c.plan(project,sheet)
        job=c.inspect_job()
        if not -2<=time.time()-job.get("modified",0)<=600 or not job.get("blank") or not job.get("datum_ok"):
            raise ValueError("Inspect a blank lower-left job with the new gadget first")
        if any(abs(job[k]-v)>.0001 for k,v in zip(("width","height","thickness"),(w,h,t))):
            raise ValueError("Sheet mismatch")
        return dict(result,snapshot=job)

    def modify(project,sheet,index,fn):
        w,h,t,pages,i,ops,notes,d=c.details(project,sheet)
        if not 1<=index<=len(pages[i]) or ops[i][index-1]["op"]!=OUT:
            raise ValueError("Select an outside part")
        fn(pages[i],ops[i],index,*bounds(pages[i][index-1][1]))
        return save(c.projects,pages,w,h,t,notes,ops,d or .25)

    @tool()
    def add_dados(project:str,sheet:int,index:int,offsets:list[float],width:float=.75,depth:float=.25)->dict:
        """Full-width horizontal dados measured up from part bottom, in inches."""
        if not 1<=len(offsets)<=100: raise ValueError("Provide 1 to 100 offsets")
        def add(p,m,i,x,y,r,u):
            for v in offsets: feature(p,m,i,"DADO",depth,rect(x,y+v,r-x,width))
        return modify(project,sheet,index,add)

    @tool()
    def add_rabbets(project:str,sheet:int,index:int,edge:str,width:float=.25,depth:float=.25)->dict:
        """One rectangular edge rabbet. Edge is left, right, top or bottom. Inches."""
        def add(p,m,i,x,y,r,u):
            box={"left":(x,y,width,u-y),"right":(r-width,y,width,u-y),
                 "top":(x,u-width,r-x,width),"bottom":(x,y,r-x,width)}[edge.lower()]
            feature(p,m,i,"RABBET",depth,rect(*box))
        return modify(project,sheet,index,add)

    @tool()
    def add_shelf_pins(project:str,sheet:int,index:int,count:int=19,inset_mm:float=37,depth_mm:float=10)->dict:
        """Two vertically centered rows of 5 mm shelf holes on 32 mm pitch."""
        def add(p,m,i,x,y,r,u): pins(p,m,i,x,y,r-x,u-y,count,inset_mm,depth_mm)
        return modify(project,sheet,index,add)

    @tool()
    def hinge_cups(project:str,sheet:int,index:int,edge:str,heights_mm:list[float],center_mm:float=22.5,depth_mm:float=12)->dict:
        """35 mm hinge cups. Specify edge left/right, center inset and heights above bottom in mm."""
        if edge not in ("left","right") or not 1<=len(heights_mm)<=12: raise ValueError("Check edge and heights")
        positive(center_mm,depth_mm)
        def add(p,m,i,x,y,r,u):
            for v in heights_mm:
                feature(p,m,i,"HINGE_35MM",depth_mm/25.4,circle(x+center_mm/25.4 if edge=="left" else r-center_mm/25.4,y+v/25.4,35/25.4))
        return modify(project,sheet,index,add)

    @tool()
    def list_projects(limit:int=25)->list[dict]:
        """Most recently saved projects, up to 100."""
        files=sorted(c.projects.glob("????????????????/plan.json"),key=lambda f:f.stat().st_mtime,reverse=True)
        return [dict(project=f.parent.name,modified=f.stat().st_mtime,overview=str(f.parent/"overview.html")) for f in files[:max(1,min(limit,100))]]

    @tool()
    def generate_cutlist(project:str)->dict:
        """Group identical blanks by name and bounding dimensions. Excludes machining features."""
        w,h,t,pages,_,ops,_,_=c.details(project,1)
        items=Counter()
        for page,meta in zip(pages,ops):
            for (name,p),m in zip(page,meta):
                if m["op"]==OUT:
                    x,y,r,u=bounds(p)
                    items[name,round(r-x,6),round(u-y,6)]+=1
        path=c.projects/project/"cutlist.csv"
        with path.open("w",newline="") as f:
            writer=csv.writer(f)
            writer.writerow(["name","width","height","thickness","quantity"])
            for (name,a,b),n in items.items(): writer.writerow([name,a,b,t,n])
        return dict(csv=str(path),parts=sum(items.values()),groups=len(items))

    @tool()
    def estimate_material(project:str,price_per_sheet:float=0)->dict:
        """Gross profile area utilization and stock price before tax, labor or tooling."""
        if not 0<=price_per_sheet<=1e7: raise ValueError("Invalid price")
        w,h,t,pages,_,ops,_,_=c.details(project,1)
        used=0
        for page,meta in zip(pages,ops):
            check(page,meta,w,h,t)
            used+=sum(abs(pc.Area(ring(p,w,h)))/1e12 for (_,p),m in zip(page,meta) if m["op"]==OUT)
        total=len(pages)*w*h
        return dict(sheets=len(pages),utilization_pct=round(100*used/total,2),
                    unused_sq_ft=round((total-used)/144,3),cost=round(len(pages)*price_per_sheet,2))

    @tool()
    def optimize_nesting(project:str,cutter:float=.25,gap:float=.75,allow_rotation:bool=False)->dict:
        """Repack bounding rectangles with attached features. Grain preserved by default. Optional whole-job 90 degree rotation."""
        positive(cutter,gap)
        w,h,t,pages,_,ops,notes,_=c.details(project,1)
        items=[]
        for page,meta in zip(pages,ops):
            check(page,meta,w,h,t)
            for j,((name,p),m) in enumerate(zip(page,meta),1):
                if m["op"]!=OUT: continue
                x,y,r,u=bounds(p)
                items.append((x,y,r,u,[(obj,op) for k,(obj,op) in enumerate(zip(page,meta),1) if k==j or op.get("parent")==j]))
        options=[]
        for rotate in range(1+int(allow_rotation)):
            parts=[Part(str(k),u-y if rotate else r-x,r-x if rotate else u-y) for k,(x,y,r,u,_) in enumerate(items)]
            try: layout=nest(parts,w,h,max(2*cutter+.0625,gap))
            except ValueError: continue
            options.append((len(layout),rotate,layout))
        if not options: raise ValueError("No layout fits")
        _,rot,layout=min(options)
        dest=[]; data=[]
        for sheet in layout:
            pg=[]; mt=[]
            for key,box in sheet:
                x,y,r,u,group=items[int(key)]
                a,b=box[0]
                owner=len(pg)+1
                for (name,p),m in group:
                    pts=[(a+u-v,b+z-x) if rot else (a+z-x,b+v-y) for z,v in p]
                    pg.append((name,pts))
                    mt.append(dict(m,parent=owner) if "parent" in m else m)
            dest.append(pg); data.append(mt)
        if rot: notes+=" All parts rotated 90 degrees counterclockwise from original layout."
        return save(c.projects,dest,w,h,t,notes,data,cutter)

    @tool()
    def diagnostics()->dict:
        """Check local installation without modifying configuration."""
        import os
        public=Path(os.environ.get("PUBLIC","."))/"Documents/Vectric Files/Gadgets"
        gadget=public/"VCarve Pro V12.5/CarveLink/CarveLink.lua"
        return dict(version="0.3.0-alpha",detected_gadget_folders=[p.name for p in public.glob("*") if p.is_dir()],
                    matching_gadget=gadget.is_file() and gadget.read_bytes()==Path(c.__file__).with_name("CarveLink.lua").read_bytes(),
                    installed=(c.home/"CarveLink.exe").is_file(),queue=c.queue_status(),
                    codex_config=(Path.home()/".codex/config.toml").is_file(),legacy_queue=(c.home/"pending.txt").exists())

    @tool()
    def pantry_cabinet(width:float=24,height:float=84,depth:float=24,thickness:float=.75,
                       shelves:int=4,holes_per_row:int=0,back:float=.25,dado_depth:float=.25,
                       fit:float=0,cutter:float=.25)->dict:
        """Tall open cabinet with a full top, bottom and applied back. No plinth. Supply anti-tip mounting separately."""
        return upper_cabinet(width=width,height=height,depth=depth,thickness=thickness,shelves=shelves,
                             holes_per_row=holes_per_row,back=back,dado_depth=dado_depth,fit=fit,cutter=cutter)

    @tool()
    def face_frame(width:float,height:float,stile:float=1.5,rail:float=1.5,thickness:float=.75,
                   intermediate_rails:int=0)->dict:
        """Separate butt-jointed face frame for a measured opening including overlays. Grain along sheet Y."""
        positive(width-2*stile,height-(2+intermediate_rails)*rail)
        if not 0<=intermediate_rails<=20: raise ValueError("Choose 0 to 20 intermediate rails")
        parts=[Part("Stile",stile,height,2),Part("Rail",rail,width-2*stile,2+intermediate_rails)]
        return save(c.projects,nest(parts,48,96,.75),48,96,thickness,
                    "Join rails between full stiles. Confirm overlay, drawer and hinge clearance before assembly.")

    @tool()
    def add_dogbones(project:str,sheet:int,index:int,cutter:float=.25,extra:float=.005)->dict:
        """Cut diagonal reliefs into square reentrant corners of one outside profile. Preview before use."""
        from math import hypot,sqrt
        from checks import SCALE,cross
        positive(cutter)
        if not 0<=extra<=cutter/4: raise ValueError("Check relief oversize")
        w,h,t,pages,k,ops,notes,d=c.details(project,sheet)
        if not 1<=index<=len(pages[k]) or ops[k][index-1]["op"]!=OUT: raise ValueError("Select outside part")
        name,pts=pages[k][index-1]
        poly=ring(pts,w,h)
        winding=1 if pc.Area(poly)>0 else -1
        tool=pc.Pyclipper()
        tool.AddPath(poly,pc.PT_SUBJECT,True)
        count=0
        radius=(cutter/2+extra)*SCALE
        for j,b in enumerate(poly):
            a,z=poly[j-1],poly[(j+1)%len(poly)]
            if cross(a,b,z)*winding>=0: continue
            v=[a[i]-b[i] for i in (0,1)]
            q=[z[i]-b[i] for i in (0,1)]
            if sum(x*y for x,y in zip(v,q)) or min(hypot(*v),hypot(*q))<2*radius:
                raise ValueError("Expected unrelieved square internal corners with enough edge length")
            center=[(b[i]+(v[i]/hypot(*v)+q[i]/hypot(*q))*cutter*SCALE/(2*sqrt(2)))/SCALE for i in (0,1)]
            tool.AddPath(ring(circle(*center,2*radius/SCALE),w,h),pc.PT_CLIP,True)
            count+=1
        if not count: raise ValueError("No internal square corners")
        result=tool.Execute(pc.CT_DIFFERENCE,pc.PFT_NONZERO,pc.PFT_NONZERO)
        if len(result)!=1: raise ValueError("Relief splits the panel")
        pages[k][index-1]=(name,pc.scale_from_clipper(result[0],SCALE))
        return save(c.projects,pages,w,h,t,notes+f" {count} reliefs on {name}, cutter {cutter} in.",ops,cutter)
