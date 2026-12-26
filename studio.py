"""Parametric assembly records. Distances are inches unless named mm."""
from pathlib import Path
import json,re,uuid,fronts,tempfile
from typing import Literal
from pydantic import BaseModel,ConfigDict
from design import Part,nest,save,positive
from installer import write_atomic
from joinery import build,feature,circle,rect
from checks import bounds,defaults,OUT

class Settings(fronts.Options):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    width:float=24
    height:float=30
    depth:float=12
    thickness:float=.75
    back:float=.25
    dado_depth:float=.25
    fit:float=0
    shelves:int=2
    holes_per_row:int=19
    pin_depth_mm:float=10
    toe_height:float=4
    toe_depth:float=3
    rabbet_depth:float=0
    blind_stop:float=0
    sheet_width:float=48
    sheet_height:float=96
    cutter:float=.25
    gap:float=.75
    doors:Literal["none","inset","overlay"]="none"
    reveal:float=.125
    frame:bool=False
    stile:float=1.5
    rail:float=1.5
    cup_edge_mm:float=5
    cup_depth_mm:float=13
    hinge_heights_mm:list[float]|None=None
    material:str="Plywood"

class Template(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    pattern:Literal["slide","pilot","blum_cup"]
    offsets_mm:list[float]
    diameter_mm:float
    depth_mm:float

def load(c,key):
    if not re.fullmatch("[a-f0-9]{16}",key): raise ValueError("Unknown cabinet")
    return json.loads((c.projects/"Cabinets"/key/"cabinet.json").read_text())

def boring(page,meta,index,pattern,positions,offsets,edge,diameter,depth):
    x,y,r,u=bounds(page[index-1][1])
    if pattern=="blum_cup":
        if diameter!=35: raise ValueError("Cup diameter must be 35 mm")
        if len(offsets)!=1 or offsets[0]<=17.5: raise ValueError("Supply a 35 mm cup center inset")
    elif pattern not in ("slide","pilot"): raise ValueError("Unknown template")
    positive(*(v/25.4 for v in (depth,diameter,*positions,*offsets)))
    if not 1<=len(positions)*len(offsets)<=300 or edge not in ("left","right"): raise ValueError("Check boring pattern")
    for h in positions:
        for k in offsets:
            a=x+k/25.4 if edge=="left" else r-k/25.4
            feature(page,meta,index,"HINGE_35MM" if pattern=="blum_cup" else "PILOT",
                    depth/25.4,circle(a,y+h/25.4,diameter/25.4))

def create(c,kind,values,values_meta):
    # Validate every project before exposing any new project IDs to the shop.
    c.projects.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=c.projects) as tmp:
        root=Path(tmp)
        result=_generate(root,kind,values,values_meta)
        for part in result.values():
            if isinstance(part,dict) and "project" in part and "directory" in part:
                dest=c.projects/part["project"]
                (root/part["project"]).rename(dest)
                part.update(directory=str(dest),overview=str(dest/"overview.html"))
        folder=c.projects/"Cabinets"/result["id"]
        folder.mkdir(parents=True)
        result["preview"]=str(folder/"assembly.html")
        (root/"assembly.html").rename(folder/"assembly.html")
        write_atomic(folder/"cabinet.json",json.dumps(result,indent=2).encode())
        return result

def _generate(root,kind,values,values_meta):
    from assembly import render
    s=Settings(**values)
    fronts.validate(kind,s)
    base=kind in fronts.BASE
    w,h,d,t=s.width,s.height,s.depth,s.thickness
    toe=s.toe_height if base else 0
    margin=max(s.gap,2*s.cutter+.0625)
    positive(s.reveal,s.rail,s.stile,s.cup_edge_mm,s.cup_depth_mm)
    if not re.fullmatch(r"[A-Za-z0-9][ A-Za-z0-9._-]{0,39}",s.material):
        raise ValueError("Check cabinet kind and material name")
    if s.frame and (s.stile<t or s.rail<t): raise ValueError("Frame must cover the case edge")
    if s.frame and (2*s.stile>=w or 2*s.rail>=h-toe):
        raise ValueError("Frame rails and stiles must leave a positive opening")
    inset=s.doors=="inset"
    setback=t+s.reveal if inset and not s.frame else 0
    appliance=fronts.appliances(s) if kind=="appliance" else None
    drawer=fronts.drawers(s) if kind=="drawer" else None
    door=fronts.doors(s,kind) if s.doors!="none" else None
    (templates,material)=values_meta
    def pattern(name,expected):
        p=templates.get(name)
        if p is None or p["pattern"]!=expected: raise ValueError(f"Select a measured {expected} template")
        if expected=="blum_cup" and p["diameter_mm"]!=35: raise ValueError("Check hinge cup diameter")
        return p
    hinge=pattern(s.hinge_pattern,"blum_cup") if s.hinge_pattern else None
    slide=pattern(s.slide_pattern,"slide") if s.slide_pattern else None
    key=uuid.uuid4().hex[:16]
    result=build(root,base,w,h,d,t,s.back,s.dado_depth,s.fit,s.shelves,s.holes_per_row,
                 s.pin_depth_mm,toe,s.toe_depth if base else 0,s.rabbet_depth,
                 s.sheet_width,s.sheet_height,s.cutter,s.gap,s.blind_stop,setback,kind in ('sink','appliance'))
    def panels(parts,notes,cups=None,stock=None):
        pages=nest(parts,s.sheet_width,s.sheet_height,margin)
        ops=[defaults(page) for page in pages]
        if cups:
            for page,meta in zip(pages,ops):
                for i,(name,_) in enumerate(list(page),1):
                    if name not in {"DoorL","DoorR","DoorStileL","DoorStileR"}: continue
                    offsets=hinge["offsets_mm"] if hinge else [17.5+s.cup_edge_mm]
                    if s.door_style!="slab" and (offsets[0]+17.5)/25.4+s.groove>=s.door_stile:
                        raise ValueError("Hinge pattern intersects the panel groove")
                    boring(page,meta,i,"blum_cup",cups,offsets,
                           "left" if name.endswith("L") else "right",35,hinge["depth_mm"] if hinge else s.cup_depth_mm)
        return save(root,pages,s.sheet_width,s.sheet_height,stock if stock is not None else t,notes,ops,s.cutter)
    if s.frame:
        result["frame"]=panels([Part("Stile",s.stile,h-toe,2),Part("Rail",w-2*s.stile,s.rail,2)],
                               "Fit rails between stiles. Align bottom with the toe opening.")
    hardware={"shelf pins":4*s.shelves if s.holes_per_row else 0}
    if door:
        spec,leaves,panels_list=door
        height=spec["height"]
        cups=s.hinge_heights_mm if s.hinge_heights_mm is not None else [100,height*25.4-100]
        if not 2<=len(cups)<=30: raise ValueError("Set 2 to 30 hinge heights per leaf")
        result["door_spec"]=spec
        result["doors"]=panels(leaves,"Back faces up. Verify hinge, plate and actual positions. Rails butt between stiles.",cups)
        if panels_list:
            note=(f"Groove depth {s.groove} in, tongue {s.panel_thickness} in, clearance {s.panel_clearance} in per edge. "
                  "Grooves and sticking require separate shop operations.")
            if spec["field"]:
                note+=f" Raised field {spec['field'][0]:g} x {spec['field'][1]:g} in. Shape the perimeter separately."
            result["panels"]=panels(panels_list,note,stock=spec["panel_stock"])
            result["shop_notes"]=[note]
        hardware.update({"hinges":2*len(cups),"mounting plates":2*len(cups),"pulls":2})
    if drawer:
        rows,faces,boxes=drawer
        result["drawers"]=rows
        result["fronts"]=panels(faces,"Top down. Check side clearances against measured slides.")
        result["boxes"]=panels(boxes,"Fit ends between sides. Attach floors underneath.",stock=s.box_thickness)
        hardware.update({"slide pairs":len(rows),"pulls":len(rows)})
        if slide:
            positive(s.slide_height_mm/25.4)
            if any(s.slide_height_mm/25.4>=row["wall"] for row in rows):
                raise ValueError("Slide height outside drawer wall")
            heights=[(row["bottom"]+s.box_thickness)*25.4+s.slide_height_mm for row in rows]
            sw,sh,st,pg,ops,notes,dia=json.loads(Path(result["case"]["directory"],"plan.json").read_bytes())
            for page,meta in zip(pg,ops):
                for i,(name,_) in enumerate(list(page),1):
                    if name in ("Left","Right"):
                        offsets=slide["offsets_mm"]
                        if max(offsets)>s.slide_length*25.4: raise ValueError("Slide offset exceeds length")
                        boring(page,meta,i,"slide",heights,offsets,
                               name.lower(),slide["diameter_mm"],slide["depth_mm"])
            result["case"]=save(root,pg,sw,sh,st,notes+" Check slide pilots from front edges.",ops,dia)
    if appliance: result["opening"]=appliance
    trim=fronts.trims(s,kind)
    if trim: result["trim"]=panels(trim,"Verify finished faces, blind return, toe skin and filler scribes before assembly.")
    if kind in ("sink","appliance","corner"):
        result.setdefault("shop_notes",[]).append({
            "sink":"Open back. Verify bowl, taps, braces, plumbing and stretcher positions. No sink cutout.",
            "appliance":"Open back. Verify the rough opening, ventilation, supports and service access.",
            "corner":"Blind corner with cover panel. Allow for the return run, handles and opening clearance."
        }[kind])
    result["material_profile"]=material if all(getattr(s,k)==v for k,v in material.items() if k in Settings.model_fields) else {}
    result["templates"]={n:templates[n] for n in (s.hinge_pattern,s.slide_pattern) if n}
    result.update(id=key,kind=kind,settings=s.model_dump(),hardware=hardware)
    render(root/"assembly.html",[(result,0,0,0,0)])
    return result

def register(c):
    @c.app.tool()
    def shop_standards(standard:str="Default",settings:dict|None=None)->dict:
        """Read or merge a named shop preset. Omit settings to see current overrides and available fields."""
        if not re.fullmatch("[a-zA-Z0-9_-]{1,40}",standard): raise ValueError("Use a short preset name")
        if standard in fronts.PRESETS and settings is not None: raise ValueError("Use a custom preset name")
        p=c.projects/"Standards"/(standard+".json")
        saved=fronts.PRESETS.get(standard) or (json.loads(p.read_text()) if p.exists() else {})
        if settings is not None:
            saved=Settings(**(saved|settings)).model_dump(exclude_unset=True)
            write_atomic(p,json.dumps(saved).encode())
        return dict(overrides=saved,fields=list(Settings.model_fields),builtins=fronts.PRESETS)

    @c.app.tool()
    def material_library(profile:str|None=None,settings:dict|None=None)->dict:
        """List or store a measured material. Specify thickness, back, fit, sheet_width, sheet_height in inches and price_per_sheet, back_sheet_price."""
        return fronts.materials(c,profile,settings)

    @c.app.tool()
    def design_cabinet(kind:str="upper",standard:str="Default",options:dict|None=None,material_profile:str|None=None)->dict:
        """Base, upper, pantry, drawer, sink, appliance or corner. Use Frameless or FaceFrame. Set doors to overlay/inset and door_style to slab/shaker/raised. See shop_standards for fields."""
        if kind not in fronts.DEFAULTS: raise ValueError("Unknown cabinet kind")
        presets=shop_standards(standard)["overrides"]
        if standard!="Default" and not presets: raise ValueError("Save the named standard first")
        profile={}
        values=fronts.DEFAULTS[kind]|presets
        if material_profile is not None:
            data=material_library().get(material_profile)
            if not data: raise ValueError("Unknown material profile")
            profile=dict(data,material=material_profile)
            values.update({k:v for k,v in profile.items() if k in Settings.model_fields})
        values.update(options or {})
        return create(c,kind,values,(hardware_library(),profile))

    @c.app.tool()
    def edit_cabinet(cabinet_id:str,changes:dict)->dict:
        """Regenerate a copy with requested settings changed. Retain saved template measurements. Separate vector edits are excluded."""
        old=load(c,cabinet_id)
        return create(c,old["kind"],old["settings"]|changes,
                      (hardware_library()|old.get("templates",{}),old.get("material_profile",{})))

    def target(project,sheet,index):
        w,h,t,pg,i,ops,notes,d=c.details(project,sheet)
        if not 1<=index<=len(pg[i]) or ops[i][index-1]["op"]!=OUT: raise ValueError("Select an outside part")
        def finish():
            return save(c.projects,pg,w,h,t,notes,ops,d or .25)
        return pg[i],ops[i],finish

    @c.app.tool()
    def hardware_library(template:str|None=None,settings:dict|None=None)->dict:
        """List or store measured templates using pattern, offsets_mm, diameter_mm and depth_mm. Built-in values are examples only."""
        records=dict(blum_cup=dict(pattern="blum_cup",offsets_mm=[22.5],diameter_mm=35,depth_mm=13),
                     slide=dict(pattern="slide",offsets_mm=[37,261],diameter_mm=3,depth_mm=10),
                     pilot=dict(pattern="pilot",offsets_mm=[37],diameter_mm=3,depth_mm=10))
        root=c.projects/"Hardware"
        if settings is not None:
            if not template or not re.fullmatch("[A-Za-z0-9_-]{1,32}",template) or template.lower() in records:
                raise ValueError("Choose a custom template name")
            item=Template(**settings)
            positive(*(v/25.4 for v in (item.diameter_mm,item.depth_mm,*item.offsets_mm)))
            if not 1<=len(item.offsets_mm)<=300: raise ValueError("Supply offsets")
            if item.pattern=="blum_cup" and (item.diameter_mm!=35 or len(item.offsets_mm)!=1):
                raise ValueError("Use one 35 mm cup per position")
            write_atomic(root/(template+".json"),item.model_dump_json().encode())
        for file in root.glob("*.json"):
            records[file.stem]=Template.model_validate_json(file.read_text()).model_dump()
        return records

    @c.app.tool()
    def hardware_boring(project:str,sheet:int,index:int,pattern:str,positions_mm:list[float],
                        offsets_mm:list[float]|None=None,edge:str="left",diameter_mm:float|None=None,depth_mm:float|None=None)->dict:
        """Slide or pilot grid, or blum_cup (35 mm, specify cup depth). Heights above bottom, offsets from indicated edge in mm."""
        page,meta,finish=target(project,sheet,index)
        preset=hardware_library().get(pattern)
        if not preset: raise ValueError("Check hardware_library")
        boring(page,meta,index,preset["pattern"],positions_mm,
               preset["offsets_mm"] if offsets_mm is None else offsets_mm,edge,
               preset["diameter_mm"] if diameter_mm is None else diameter_mm,
               preset["depth_mm"] if depth_mm is None else depth_mm)
        return finish()

    @c.app.tool()
    def joinery_feature(project:str,sheet:int,index:int,kind:str,x:float,y:float,
                        length:float=2,width:float=.5,depth:float=.25,diameter_mm:float=8)->dict:
        """Local inches. Mortise or blind_dado rectangle, dowel center, or left-edge integral tenon within rectangular blank (x=0, width=projection, length along Y)."""
        page,meta,finish=target(project,sheet,index)
        name,pts=page[index-1]
        a,b,r,u=bounds(pts)
        positive(length,width,depth,diameter_mm)
        if kind=="tenon":
            if x!=0 or len(pts)!=4 or set(map(tuple,pts))!=set(rect(a,b,r-a,u-b)) or not (0<y<y+length<u-b and width<r-a):
                raise ValueError("Check the rectangular tenon blank and shoulders")
            page[index-1]=(name,[(a+width,b),(r,b),(r,u),(a+width,u),(a+width,b+y+length),(a,b+y+length),(a,b+y),(a+width,b+y)])
        elif kind=="dowel":
            feature(page,meta,index,"DOWEL",depth,circle(a+x,b+y,diameter_mm/25.4))
        elif kind in ("mortise","blind_dado"):
            feature(page,meta,index,"MORTISE" if kind=="mortise" else "DADO",depth,rect(a+x,b+y,length,width))
        else: raise ValueError("Unknown joint")
        return finish()
