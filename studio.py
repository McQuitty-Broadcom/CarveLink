"""Parametric assembly records. Distances are inches unless named mm."""
from pathlib import Path
import json,re,uuid
from typing import Literal
from pydantic import BaseModel,ConfigDict
from design import Part,nest,save,positive
from installer import write_atomic
from joinery import build,feature,circle,rect
from checks import bounds,defaults,OUT

class Settings(BaseModel):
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
        diameter=35
        if len(offsets)!=1 or offsets[0]<=17.5: raise ValueError("Supply a 35 mm cup center inset")
    elif pattern not in ("slide","pilot"): raise ValueError("Unknown template")
    positive(depth,diameter,*positions,*offsets)
    if not 1<=len(positions)*len(offsets)<=300 or edge not in ("left","right"): raise ValueError("Check boring pattern")
    for h in positions:
        for k in offsets:
            a=x+k/25.4 if edge=="left" else r-k/25.4
            feature(page,meta,index,"HINGE_35MM" if pattern=="blum_cup" else "PILOT",
                    depth/25.4,circle(a,y+h/25.4,diameter/25.4))

def create(c,kind,values):
    from assembly import render
    s=Settings(**values)
    base=kind=="base"
    w,h,d,t=s.width,s.height,s.depth,s.thickness
    toe=s.toe_height if base else 0
    margin=max(s.gap,2*s.cutter+.0625)
    positive(s.reveal,s.rail,s.stile,s.cup_edge_mm,s.cup_depth_mm)
    if kind not in ("base","upper","pantry") or not re.fullmatch(r"[A-Za-z0-9][ A-Za-z0-9._-]{0,39}",s.material):
        raise ValueError("Check cabinet kind and material name")
    if s.frame and (s.stile<t or s.rail<t): raise ValueError("Frame must cover the case edge")
    inset=s.doors=="inset"
    setback=t+s.reveal if inset and not s.frame else 0
    key=uuid.uuid4().hex[:16]
    folder=c.projects/"Cabinets"/key
    result=build(c.projects,base,w,h,d,t,s.back,s.dado_depth,s.fit,s.shelves,s.holes_per_row,
                 s.pin_depth_mm,toe,s.toe_depth if base else 0,s.rabbet_depth,
                 s.sheet_width,s.sheet_height,s.cutter,s.gap,s.blind_stop,setback)
    def panels(parts,notes,cups=None):
        pages=nest(parts,s.sheet_width,s.sheet_height,margin)
        ops=[defaults(page) for page in pages]
        if cups:
            for page,meta in zip(pages,ops):
                for i,(name,_) in enumerate(list(page),1):
                    boring(page,meta,i,"blum_cup",cups,[17.5+s.cup_edge_mm],
                           "left" if name=="DoorL" else "right",35,s.cup_depth_mm)
        return save(c.projects,pages,s.sheet_width,s.sheet_height,t,notes,ops,s.cutter)
    if s.frame:
        result["frame"]=panels([Part("Stile",s.stile,h-toe,2),Part("Rail",w-2*s.stile,s.rail,2)],
                               "Fit rails between stiles. Align bottom with the toe opening.")
    hardware={"shelf pins":4*s.shelves if s.holes_per_row else 0}
    if s.doors!="none":
        # An unframed upper has an inset top and bottom and exposed side horns.
        edge=s.stile if s.frame else t
        bottom=s.rail if s.frame else (t+.25 if base else 2*t)
        top=s.rail if s.frame else (t if base else 2*t)
        leaf=(w-3*s.reveal-(2*edge if inset else 0))/2
        height=h-toe-2*s.reveal-(bottom+top if inset else 0)
        positive(leaf,height)
        cups=s.hinge_heights_mm if s.hinge_heights_mm is not None else [100,height*25.4-100]
        if len(cups)<2: raise ValueError("Set at least two hinge heights per leaf")
        result["doors"]=panels([Part(n,leaf,height) for n in ("DoorL","DoorR")],
            "Back faces up. Match actual hinge, cup, plate and required quantity before boring.",cups)
        hardware.update({"hinges":2*len(cups),"mounting plates":2*len(cups),"pulls":2})
    result.update(id=key,kind=kind,settings=s.model_dump(),hardware=hardware,
                  preview=str(folder/"assembly.html"))
    folder.mkdir(parents=True)
    render(folder/"assembly.html",[(result,0,0,0,0)])
    write_atomic(folder/"cabinet.json",json.dumps(result,indent=2).encode())
    return result

def register(c):
    @c.app.tool()
    def shop_standards(standard:str="Default",settings:dict|None=None)->dict:
        """Read or merge a named shop preset. Omit settings to see current overrides and available fields."""
        if not re.fullmatch("[a-zA-Z0-9_-]{1,40}",standard): raise ValueError("Use a short preset name")
        p=c.projects/"Standards"/(standard+".json")
        saved=json.loads(p.read_text()) if p.exists() else {}
        if settings is not None:
            saved=Settings(**(saved|settings)).model_dump(exclude_unset=True)
            write_atomic(p,json.dumps(saved).encode())
        return dict(overrides=saved,fields=list(Settings.model_fields))

    @c.app.tool()
    def design_cabinet(kind:str="upper",standard:str="Default",options:dict|None=None)->dict:
        """Base, upper or pantry. Use shop_standards to list options. Set doors to overlay/inset/none and frame to true for a face frame."""
        presets=shop_standards(standard)["overrides"]
        if standard!="Default" and not presets: raise ValueError("Save the named standard first")
        defaults={"base":dict(height=34.5,depth=24,shelves=1,holes_per_row=0),
                  "pantry":dict(height=84,depth=24,shelves=4,holes_per_row=0)}
        return create(c,kind,defaults.get(kind,{})|presets|(options or {}))

    @c.app.tool()
    def edit_cabinet(cabinet_id:str,changes:dict)->dict:
        """Regenerate a copy from a design_cabinet recipe with only the requested settings changed. Separate vector edits are excluded."""
        old=load(c,cabinet_id)
        return create(c,old["kind"],old["settings"]|changes)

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
            positive(item.diameter_mm,item.depth_mm,*item.offsets_mm)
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
