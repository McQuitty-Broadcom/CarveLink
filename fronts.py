"""Case variants and front schedules. All construction dimensions in inches."""
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from design import Part,positive
from installer import write_atomic

class Material(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    thickness:float=Field(gt=0,le=4)
    back:float=Field(default=.25,gt=0,le=4)
    fit:float=Field(default=0,ge=0)
    sheet_width:float=Field(default=48,gt=0,le=1000)
    sheet_height:float=Field(default=96,gt=0,le=1000)
    price_per_sheet:float=Field(default=0,ge=0,le=1e7)
    back_sheet_price:float=Field(default=0,ge=0,le=1e7)

class Options(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    door_style:Literal["slab","shaker","raised"]="slab"
    door_stile:float=2.25
    door_rail:float=2.25
    panel_thickness:float=.25
    groove:float=.25
    panel_clearance:float=.0625
    raise_width:float=1
    blind_side:Literal["left","right"]="left"
    blind_width:float=18
    filler_left:float=0
    filler_right:float=0
    finished_ends:Literal["none","left","right","both"]="none"
    decorative_toe:bool=False
    drawer_heights:list[float]=Field(default_factory=list,max_length=12)
    slide_length:float=18
    slide_clearance:float=.5
    box_thickness:float=.5
    slide_pattern:str|None=None
    slide_height_mm:float=25
    hinge_pattern:str|None=None
    appliance_width:float|None=None
    appliance_height:float|None=None
    appliance_depth:float|None=None

BASE=("base","corner","sink","appliance","drawer")
PRESETS={"Frameless":{"frame":False},"FaceFrame":{"frame":True,"stile":1.5,"rail":1.5}}
DEFAULTS={k:dict(height=34.5,depth=24,shelves=int(k=="base"),holes_per_row=0) for k in BASE}
DEFAULTS.update(pantry=dict(height=84,depth=24,shelves=4,holes_per_row=0),
                upper={},corner=dict(DEFAULTS["corner"],width=42,doors="overlay"),
                sink=dict(DEFAULTS["sink"],width=36),
                appliance=dict(DEFAULTS["appliance"],width=30),
                drawer=dict(DEFAULTS["drawer"],drawer_heights=[6,10,14]))

def materials(c,name=None,settings=None):
    root=c.projects/"Materials"
    if settings is not None:
        if not name or not re.fullmatch("[A-Za-z0-9_-]{1,32}",name):
            raise ValueError("Supply a short material name")
        m=Material.model_validate(settings)
        if m.fit>=m.thickness/2: raise ValueError("Check material fit")
        write_atomic(root/(name+".json"),m.model_dump_json().encode())
    return {p.stem:Material.model_validate_json(p.read_bytes()).model_dump() for p in root.glob("*.json")}

def extensions(s):
    t=s["thickness"]
    return tuple(s.get("filler_"+side,0)+t*(s.get("finished_ends") in (side,"both")) for side in ("left","right"))

def validate(kind,s):
    base=kind in BASE
    if kind not in DEFAULTS: raise ValueError("Unknown cabinet kind")
    if not base and s.decorative_toe: raise ValueError("Toe skin requires a base")
    if min(s.filler_left,s.filler_right)<0: raise ValueError("Negative filler")
    if s.decorative_toe and s.toe_depth<=s.thickness: raise ValueError("Toe skin does not fit")
    if kind=="corner":
        if s.blind_width<s.thickness: raise ValueError("Blind cover must span the side")
        positive(s.blind_width,s.width-s.blind_width-2*s.thickness)
        if s.frame or s.doors!="overlay": raise ValueError("Blind corner uses frameless overlay doors")
    if kind in ("sink","appliance","drawer") and (s.shelves or s.holes_per_row):
        raise ValueError("Use an unobstructed opening with zero shelves and pin rows")
    if kind in ("appliance","drawer") and s.doors!="none":
        raise ValueError("Choose an open appliance bay or drawer fronts")
    if kind=="drawer" and s.frame: raise ValueError("Drawer slides require a frameless case")
    if (kind=="drawer")!=bool(s.drawer_heights): raise ValueError("Supply drawer heights only on a drawer base")
    if s.slide_pattern and kind!="drawer": raise ValueError("Slide drilling requires drawers")
    if s.doors=="none" and (s.hinge_pattern or s.door_style!="slab"):
        raise ValueError("Select overlay or inset doors")
    if kind in ("sink","appliance") and s.rabbet_depth: raise ValueError("Open back cannot be rabbeted")
    if kind!="appliance" and any(v is not None for v in (s.appliance_width,s.appliance_height,s.appliance_depth)):
        raise ValueError("Appliance dimensions require an appliance bay")

def opening(s):
    edge=s.stile if s.frame else s.thickness
    low=max(s.rail if s.frame else 0,.25+s.thickness+s.fit)
    high=s.rail if s.frame else s.thickness
    return [s.width-2*edge,s.height-s.toe_height-low-high,s.depth-s.back]

def appliances(s):
    room=opening(s)
    values=[s.appliance_width,s.appliance_height,s.appliance_depth]
    if any(v is not None for v in values):
        if any(v is None or v<=0 or v>limit for v,limit in zip(values,room)):
            raise ValueError("Supply all three appliance clearances within the available opening")
    positive(*room)
    return dict(clear_inches=room,required_inches=values)

def doors(s,kind):
    t=s.thickness
    base=kind in BASE
    toe=s.toe_height if base else 0
    inset=s.doors=="inset"
    edge=s.stile if s.frame else t
    bottom=s.rail if s.frame else (t+.25 if base else 2*t)
    top=s.rail if s.frame else (t if base else 2*t+s.fit)
    blind=s.blind_width if kind=="corner" else 0
    leaf=(s.width-blind-3*s.reveal-(2*edge if inset else 0))/2
    height=s.height-toe-2*s.reveal-(bottom+top if inset else 0)
    positive(leaf,height)
    start=(edge if inset else 0)+s.reveal+(blind if s.blind_side=="left" else 0)
    y=toe+s.reveal+(bottom if inset else 0)
    spec=dict(style=s.door_style,width=leaf,height=height,x=start,y=y)
    if s.door_style=="slab":
        return spec,[Part(n,leaf,height) for n in ("DoorL","DoorR")],[]
    a,b=s.door_stile,s.door_rail
    inner=leaf-2*a
    inside=height-2*b
    positive(a,b,inner,inside,s.panel_thickness,s.groove,s.panel_clearance)
    if not s.panel_clearance<s.groove<min(a,b) or s.panel_thickness>=t:
        raise ValueError("Check groove depth, panel tongue and per-edge panel clearance")
    if not s.hinge_pattern and (35+s.cup_edge_mm)/25.4+s.groove>=a:
        raise ValueError("Hinge cup would intersect the panel groove")
    inset_panel=s.groove-s.panel_clearance
    pw,ph=inner+2*inset_panel,inside+2*inset_panel
    raised=s.door_style=="raised"
    if raised: positive(s.raise_width,inner-2*s.raise_width,inside-2*s.raise_width)
    spec.update(stile=a,rail=b,panel_width=pw,panel_height=ph,
                panel_stock=t if raised else s.panel_thickness,
                tongue=s.panel_thickness,groove=s.groove,clearance=s.panel_clearance,
                field=[inner-2*s.raise_width,inside-2*s.raise_width] if raised else None)
    # Rails butt between stiles. Grooves and raised field are separate shop operations.
    parts=[Part("DoorStileL",a,height),Part("DoorStileR",a,height),
           Part("InnerStile",a,height,2),Part("DoorRail",inner,b,4)]
    return spec,parts,[Part("RaisedPanel" if raised else "FlatPanel",pw,ph,2)]

def doors_from_legacy(settings,kind):
    from types import SimpleNamespace
    return doors(SimpleNamespace(door_style="slab",blind_side="left",**settings),kind)[0]

def trims(s,kind):
    base=kind in BASE
    h=s.height-(s.toe_height if base else 0)
    parts=[]
    for side in ["left","right"]:
        suffix=side.title()
        width=getattr(s,"filler_"+side)
        if width: parts.append(Part("Filler"+suffix,width,h))
        if s.finished_ends in (side,"both"): parts.append(Part("End"+suffix,s.depth,h))
    if s.decorative_toe: parts.append(Part("ToeSkin",s.width-2*s.thickness,s.toe_height))
    if kind=="corner": parts.append(Part("BlindCover",s.blind_width,h))
    return parts

def drawers(s):
    t=s.thickness
    g=s.reveal
    bt=s.box_thickness
    slide=s.slide_length
    width=s.width-2*(t+s.slide_clearance)
    n=len(s.drawer_heights)
    if abs(sum(s.drawer_heights)+g*(n+1)-(s.height-s.toe_height))>1e-6:
        raise ValueError("Front heights plus all reveals must equal height above toe")
    positive(bt,slide,s.slide_clearance,width-2*bt,slide-2*bt,s.width-2*g)
    if slide+.25>s.depth-s.back: raise ValueError("Insufficient depth for slide")
    y=s.height-g
    boxes,faces,spec=[],[],[]
    for i,v in enumerate(s.drawer_heights,1):
        y-=v
        low=max(y,s.toe_height+.25+t+s.fit)+.5
        high=min(y+v,s.height-t)-.5
        wall=high-low-bt
        if wall<2: raise ValueError("Drawer front too short for box")
        spec.append(dict(y=y,height=v,bottom=low,wall=wall,width=width))
        faces.append(Part(f"Front{i}",s.width-2*g,v))
        boxes.extend([Part(f"Side{i}",slide,wall,2),Part(f"End{i}",width-2*bt,wall,2),
                      Part(f"Floor{i}",width,slide)])
        y-=g
    return spec,faces,boxes
