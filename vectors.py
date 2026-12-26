"""Intentionally narrow import formats. Reject unsupported geometry."""
from defusedxml import ElementTree as ET
import pyclipper as pc
import re

def read(path,w,h):
    if path.stat().st_size>5_000_000: raise ValueError("File too large")
    result=[]
    if path.suffix.lower()==".svg":
        root=ET.parse(path).getroot()
        a,b,c,d=map(float,root.attrib["viewBox"].replace(","," ").split())
        for el in root.iter():
            tag=el.tag.split("}")[-1]
            if "transform" in el.attrib: raise ValueError("Flatten transforms first")
            if tag in ("svg","g","title","desc"): continue
            if tag=="polygon":
                coords=[float(n) for n in re.split("[, ]+", " ".join(el.attrib["points"].split()))]
                if len(coords)%2: raise ValueError("Odd SVG coordinate count")
                pts=list(zip(coords[::2],coords[1::2]))
            elif tag=="rect" and not {"rx","ry"}.intersection(el.attrib):
                x,y,u,v=[float(el.get(k,0)) for k in ("x","y","width","height")]
                pts=[(x,y),(x+u,y),(x+u,y+v),(x,y+v)]
            else: raise ValueError("Only plain polygons and rectangles supported")
            result.append([((x-a)*w/c,h-(y-b)*h/d) for x,y in pts])
    elif path.suffix.lower()==".dxf":
        lines=path.read_text(encoding="latin1").splitlines()
        pairs=[(int(k),v.strip()) for k,v in zip(lines[::2],lines[1::2])]
        idx=pairs.index((2,"ENTITIES"))+1
        current=None
        while idx<len(pairs):
            code,kind=pairs[idx]
            idx+=1
            if code!=0: raise ValueError("Malformed DXF")
            if kind=="ENDSEC": break
            fields=[]
            while idx<len(pairs) and pairs[idx][0]!=0:
                fields.append(pairs[idx])
                idx+=1
            f=dict(fields)
            if any(k==42 and float(v)!=0 for k,v in fields): raise ValueError("Curves unsupported")
            if kind in ("POLYLINE","LWPOLYLINE") and int(f.get(70,0)) & 1 and current is None:
                if kind=="POLYLINE": current=[]
                else: result.append(list(zip(*[[float(v) for k,v in fields if k==n] for n in (10,20)],strict=True)))
            elif kind=="VERTEX" and current is not None: current.append((float(f[10]),float(f[20])))
            elif kind=="SEQEND" and current is not None:
                result.append(current)
                current=None
            else: raise ValueError("Expected closed straight 2D polylines only")
        if current is not None: raise ValueError("Unfinished polyline")
    else: raise ValueError("Choose SVG or DXF")
    return result

def offset(page,diameter,w,h):
    paths=[]
    for name,poly in page:
        tool=pc.PyclipperOffset()
        tool.AddPath(pc.scale_to_clipper(poly,100000),pc.JT_MITER,pc.ET_CLOSEDPOLYGON)
        curves=tool.Execute(diameter*50000)
        if len(curves)!=1: raise ValueError("Check geometry")
        path=pc.scale_from_clipper(curves[0],100000)
        if any(x<diameter/2 or x>w-diameter/2 or y<diameter/2 or y>h-diameter/2 for x,y in path):
            raise ValueError("Cutter extends beyond stock")
        paths.append(path)
    return paths

