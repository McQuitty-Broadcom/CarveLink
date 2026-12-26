"""Read a bounded subset of SVG and DXF without external references."""
import math
import re

import ezdxf
import ezdxf.path as ep
from defusedxml import ElementTree as ET
from curves import NUMBER, Transform, arc, bounded, mapped, num, path_data, poly, require, shape


def numbers(s):
    require(not re.sub(NUMBER, "", s).strip(" \r\n\t,"), "Invalid coordinate list")
    return [num(float(v),-1e7,1e7) for v in re.findall(NUMBER,s)]


def transform(s):
    require(len(s)<=2048, "Too many SVG transforms")
    t = Transform()
    while s.strip():
        m = re.match(r"\s*,?\s*([a-zA-Z]+)\s*\(([^()]*)\)", s)
        require(m, "Unsupported SVG transform")
        cmd, args = m.groups()
        a = numbers(args)
        if cmd == "matrix" and len(a)==6:
            t = t.transform(a)
        elif cmd == "translate" and len(a) in (1,2):
            t = t.translate(*a)
        elif cmd == "scale" and len(a) in (1,2):
            t = t.scale(*a)
        elif cmd == "rotate" and len(a) in (1,3):
            x,y = a[1:] if len(a)==3 else (0,0)
            t = t.translate(x,y).rotate(math.radians(a[0])).translate(-x,-y)
        elif cmd in ("skewX","skewY") and len(a)==1:
            angle = math.radians(a[0])
            t = t.skew(angle,0) if cmd=="skewX" else t.skew(0,angle)
        else:
            raise ValueError("Invalid SVG transform")
        s = s[m.end():]
    return t


def inches(s):
    m = re.fullmatch("("+NUMBER+")(in|mm|cm|pt|px)?", s.strip())
    require(m, "Use absolute SVG dimensions")
    return num(float(m[1]),.00001,1e7)/{"in":1,"mm":25.4,"cm":2.54,"pt":72,"px":96,None:96}[m[2]]


def element(tag, attrs):
    def n(k):
        return num(float(attrs.get(k,0)))
    if tag == "path":
        return path_data(attrs["d"])
    if tag == "line":
        return [poly([(n("x1"),n("y1")),(n("x2"),n("y2"))], False)]
    if tag in ("polygon","polyline"):
        a = numbers(attrs["points"])
        require(len(a)%2 == 0, "Incomplete point")
        return [poly(list(zip(a[::2],a[1::2])), tag=="polygon")]
    if tag in ("ellipse","circle"):
        rx, ry = (n("r"),)*2 if tag=="circle" else (n("rx"),n("ry"))
        return [arc(n("cx"),n("cy"),rx,ry)]
    if tag == "rect":
        require("rx" not in attrs or "ry" not in attrs or n("rx")==n("ry"), "Convert elliptical corners to paths")
        return shape(dict(kind="rect",x=n("x"),y=n("y"),width=n("width"),height=n("height"),radius=n("rx") or n("ry")))
    raise ValueError("Convert SVG "+tag+" to visible paths before import")


def svg(raw,w,h):
    root = ET.fromstring(raw, forbid_dtd=True)
    require(root.tag.split("}")[-1]=="svg", "Expected SVG root")
    a = root.attrib
    aspect = " ".join(a.get("preserveAspectRatio","xMidYMid meet").split())
    require(aspect in ("xMidYMid","xMidYMid meet","none"), "Unsupported SVG aspect ratio mode")
    if "viewBox" in a:
        x,y,vw,vh = numbers(a["viewBox"])
    else:
        x,y = 0,0
        vw,vh = inches(a["width"])*96,inches(a["height"])*96
    require(vw>0 and vh>0, "Empty viewBox")
    require(("width" in a)==("height" in a), "Give both SVG dimensions")
    sw,sh = (inches(a["width"]),inches(a["height"])) if "width" in a else (w,h)
    sx,sy = sw/vw,sh/vh
    if aspect != "none":
        sx = sy = min(sx,sy)
    t = Transform().translate((sw-vw*sx)/2,h-(sh-vh*sy)/2).scale(sx,-sy).translate(-x,-y)

    def walk(node,t,level):
        tag = node.tag.split("}")[-1]
        require(level < 32, "Deep SVG grouping")
        if tag in ("title","desc","metadata"):
            return
        attrs = node.attrib
        require(not attrs.keys() & {"clip-path","mask","filter","display","visibility","style","class","opacity"}
                and not any(k.startswith("on") or k.endswith("href") for k in attrs), "Expand effects, hidden objects and styles before import")
        t = t.transform(transform(attrs.get("transform","")))
        if node is root or tag=="g":
            for child in node:
                yield from walk(child,t,level+1)
        else:
            require(not len(node), "Nested SVG elements must be expanded")
            for p in element(tag,attrs):
                yield bounded(mapped(p,t))
    yield from walk(root,t,0)


def dxf(file):
    doc = ezdxf.readfile(file)
    require(doc.units in (1,4), "DXF requires declared inches or millimeters")
    t = Transform().scale(1 if doc.units==1 else 1/25.4)
    for e in doc.modelspace():
        kind = e.dxftype()
        require(kind in {"ARC","CIRCLE","ELLIPSE","LWPOLYLINE","LINE","POLYLINE","SPLINE"}, "Expand DXF "+kind+" first")
        layer = doc.layers.get(e.dxf.layer)
        require(not (layer.is_off() or layer.is_frozen() or e.dxf.get("invisible",0)), "Remove hidden DXF objects")
        if kind=="SPLINE":
            require(e.control_point_count() in range(2,513) and 1<=e.dxf.degree<=5, "Simplify spline to control points")
        if kind=="POLYLINE":
            require(e.is_2d_polyline, "Expected 2D polyline")
        yield bounded(mapped(ep.make_path(e,segments=16),t))


def read(projects,filename,w,h):
    require(re.fullmatch(r"[^\\/:*?\"<>|\x00-\x1f]+\.(svg|dxf)",filename,re.I), "Use a plain Inbox SVG or DXF filename")
    folder = (projects/"Inbox").resolve()
    file = (folder/filename).resolve()
    require(file.parent==folder and file.is_file() and file.stat().st_size <= 2_000_000, "Expected an Inbox file up to 2 MB")
    paths = svg(file.read_bytes(),w,h) if file.suffix.lower()==".svg" else dxf(file)
    result = []
    count = 0
    for i,p in enumerate(paths,1):
        count += len(p)
        require(count <= 30000,"Simplify imported artwork")
        require(i<=500, "At most 500 imported contours")
        result.append(dict(kind="path",id=f"Vector{i}",d=serialize(p)))
    return result


def fmt(x):
    return f"{x:.8f}".rstrip("0").rstrip(".") or "0"


def serialize(p,height=None):
    def xy(v):
        return fmt(v.x)+" "+fmt(v.y if height is None else height-v.y)
    result = ["M"+xy(p.start)]
    for seg in p:
        if seg.type==ep.Command.CURVE4_TO:
            result.append("C"+xy(seg.ctrl1)+" "+xy(seg.ctrl2)+" "+xy(seg.end))
        elif seg.type==ep.Command.CURVE3_TO:
            result.append("Q"+xy(seg.ctrl)+" "+xy(seg.end))
        elif seg.type==ep.Command.LINE_TO:
            result.append("L"+xy(seg.end))
        else:
            raise ValueError("Split compound subpaths")
    if p.is_closed:
        result.append("Z")
    return " ".join(result)
