"""Inch-space vector primitives, curve conversion and planar editing."""
import math
import os
import re
from pathlib import Path

import ezdxf.path as ep
from ezdxf.math import BSpline, Matrix44, Vec3
from fontTools.misc.transform import Transform
from fontTools.pens.basePen import BasePen
from fontTools.svgLib.path import parse_path
from fontTools.svgLib.path.arc import EllipticalArc
from fontTools.ttLib import TTFont
import pyclipper as pc
import checks

TOL = .00025
S = checks.SCALE
NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def num(v, low=-10000, high=10000):
    require(type(v) in (int, float) and low <= v <= high, f"Expected a number in [{low}, {high}]")
    return float(v)


def name(s):
    require(isinstance(s, str) and re.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,39}", s), "Use a short alphanumeric vector ID")
    require(s.casefold() != "defpoints", "Defpoints is reserved by DXF. Choose another vector ID.")
    return s


def fields(data, allowed):
    require(isinstance(data, dict) and not data.keys() - set(allowed.split()), "Expected fields from " + allowed)


def mapped(p, t):
    a, b, c, d, x, y = t
    require(all(math.isfinite(v) for v in t) and abs(a*d-b*c) > 1e-16, "Degenerate transform")
    return p.transform(Matrix44([a,b,0,0, c,d,0,0, 0,0,1,0, x,y,0,1]))


def bounded(p):
    require(0 < len(p) <= 12000, "Empty or overly complex vector")
    for v in p.control_vertices():
        require(abs(v.x) <= 10000 and abs(v.y) <= 10000 and abs(v.z) < 1e-7, "Expected finite planar artwork")
    return p


def flat(p):
    bounded(p)
    xy = []
    for v in p.flattening(TOL, segments=4):
        if not xy or math.dist(xy[-1], v.vec2) > 1e-7:
            xy.append((v.x, v.y))
        require(len(xy) <= 9999, "Too many points in flattened contour")
    if p.is_closed:
        xy.pop()
    require(len(xy) >= (3 if p.is_closed else 2), "Degenerate contour")
    return xy


def point(v):
    require(isinstance(v, (list, tuple)) and len(v) == 2, "Expected [x,y]")
    return num(v[0]), num(v[1])


def poly(points, closed=True):
    require(type(closed) is bool and 2 <= len(points) <= 9999, "Invalid polyline")
    p = ep.Path(point(points[0]))
    for v in points[1:]:
        p.line_to(point(v))
    if closed:
        p.close()
    return p


def fillet(p, r):
    require(p.is_closed and all(i.type == ep.Command.LINE_TO for i in p), "Fillet needs a closed polygon")
    rings([p])
    pts = [Vec3(v) for v in flat(p)]
    trim = []
    for i, b in enumerate(pts):
        angle = (pts[i-1]-b).angle_between(pts[(i+1) % len(pts)]-b)
        require(.0001 < angle < math.pi-.0001, "Remove collinear vertices before rounding")
        trim.append(num(r, .0001) / math.tan(angle/2))
    for i, b in enumerate(pts):
        require(trim[i-1]+trim[i] < b.distance(pts[i-1]), "Fillet radius too large")
    start = pts[-1].lerp(pts[0], trim[-1] / (trim[-1]+trim[0]))
    return ep.fillet([start, *pts, start], r)


def arc(x, y, rx, ry, start=0, sweep=360):
    num(rx, .0001)
    num(ry, .0001)
    num(abs(sweep), .001, 360)
    n = math.ceil(abs(sweep)/22.5)
    step = math.radians(sweep)/n
    k = 4/3 * math.tan(step/4)

    def pos(i, offset=0):
        angle = math.radians(start)+step*i
        a, b = math.cos(angle), math.sin(angle)
        return x + rx*(a-offset*b), y + ry*(b+offset*a)

    p = ep.Path(pos(0))
    for i in range(n):
        end = p.start if i == n-1 and abs(sweep) == 360 else pos(i+1)
        p.curve4_to(end, pos(i, k), pos(i+1, -k))
    return p


class FineArc(EllipticalArc):
    """Use sub-quadrants for large arcs and preserve their exact end points."""
    def draw(self, pen):
        if self.current_point == self.target_point:
            return
        dest = self.target_point.real, self.target_point.imag
        if not self.rx or not self.ry:
            pen.lineTo(dest)
            return
        require(self._parametrize(), "Invalid SVG arc")
        center = self.center_point
        t = Transform().rotate(self.angle).scale(self.rx,self.ry).translate(center.real,center.imag)
        span = math.degrees(self.theta_arc)
        if abs(span)<.001:
            pen.lineTo(dest)
            return
        unit = arc(0,0,1,1,math.degrees(self.theta1),span)
        for i,seg in enumerate(mapped(unit,t)):
            end = dest if i==len(unit)-1 else tuple(seg.end.vec2)
            pen.curveTo(tuple(seg.ctrl1.vec2),tuple(seg.ctrl2.vec2),end)


class Pen(BasePen):
    def __init__(self, glyphs=None):
        super().__init__(glyphs)
        self.paths = []

    def _moveTo(self, pt):
        self.paths.append(ep.Path(point(pt)))

    def _lineTo(self, pt):
        self.paths[-1].line_to(point(pt))

    def _curveToOne(self, a, b, pt):
        self.paths[-1].curve4_to(point(pt), point(a), point(b))

    def _qCurveToOne(self, a, pt):
        self.paths[-1].curve3_to(point(pt), point(a))

    def _closePath(self):
        self.paths[-1].close()


def path_data(d):
    require(isinstance(d, str) and len(d) <= 400000 and d.lstrip().startswith(("M", "m")), "Expected SVG path data")
    require(len(re.findall(NUMBER, d)) <= 50000, "Too many path coordinates")
    rest = re.sub(NUMBER, "", d)
    require(re.fullmatch(r"[\s,MmZzLlHhVvCcSsQqTtAa]*", rest), "Unsupported SVG path command")
    pen = Pen()
    try:
        parse_path(d, pen, arc_class=FineArc)
    except (IndexError, TypeError, AssertionError, ArithmeticError, ValueError) as exc:
        raise ValueError("Malformed SVG path") from exc
    return [bounded(p) for p in pen.paths]


def letters(data):
    fonts = {"sans":"arial.ttf", "serif":"times.ttf", "mono":"cour.ttf"}
    font = data.get("font", "sans")
    value = data["text"]
    require(font in fonts and isinstance(value, str) and 0 < len(value) <= 160 and value.strip(), "Use sans, serif or mono and 1-160 characters")
    file = Path(os.environ.get("SystemRoot", "C:/Windows")) / "Fonts" / fonts[font]
    require(file.is_file(), f"Install {fonts[font]} before using this font")
    paths = []
    with TTFont(file) as face:
        glyphs = face.getGlyphSet()
        cmap = face.getBestCmap()
        scale = num(data["height"], .001)/face["glyf"][cmap[ord("H")]].yMax
        x = num(data["x"])
        for char in value:
            require(ord(char) in cmap, "Missing glyph in selected font")
            glyph = glyphs[cmap[ord(char)]]
            pen = Pen(glyphs)
            glyph.draw(pen)
            tr = Transform().translate(x, num(data["y"])).scale(scale)
            paths.extend(mapped(p, tr) for p in pen.paths)
            x += glyph.width*scale + num(data.get("spacing", 0))
    return paths


SHAPES = dict(path="d", polygon="points", polyline="points", spline="points",
              circle="x y radius", arc="x y radius start sweep", rect="x y width height radius",
              text="x y height text font spacing")


def shape(data):
    kind = data["kind"]
    require(kind in SHAPES, "Unknown shape")
    fields(data, "id kind "+SHAPES[kind])
    if kind == "path":
        return path_data(data["d"])
    if kind == "text":
        return letters(data)
    if kind == "spline":
        require(4 <= len(data["points"]) <= 256, "Expected 4-256 cubic spline control points")
        p = ep.Path()
        ep.add_spline(p, BSpline([point(v) for v in data["points"]]))
        return [p]
    if kind in ("polygon","polyline"):
        return [poly(data["points"], kind == "polygon")]
    x, y = num(data["x"]), num(data["y"])
    if kind == "rect":
        w, h = num(data["width"], .001), num(data["height"], .001)
        p = poly([(x,y),(x+w,y),(x+w,y+h),(x,y+h)])
        return [fillet(p, data["radius"]) if data.get("radius", 0) != 0 else p]
    r = num(data["radius"], .0001)
    return [arc(x, y, r, r, num(data["start"]), num(data["sweep"])) if kind == "arc" else arc(x,y,r,r)]


def rings(paths):
    require(all(p.is_closed for p in paths), "Closed contours required")
    result = []
    total = 0
    for p in paths:
        pts = flat(p)
        total += len(pts)
        require(total <= 30000, "Simplify contours before editing")
        result.append(checks.ring(pts,10000,10000))
    return result


def boolean(a, b, op):
    cutter = pc.Pyclipper()
    cutter.AddPaths(a, pc.PT_SUBJECT, True)
    cutter.AddPaths(b, pc.PT_CLIP, True)
    return cutter.Execute(op, pc.PFT_EVENODD, pc.PFT_EVENODD)


BOOL = dict(union=pc.CT_UNION, subtract=pc.CT_DIFFERENCE, intersection=pc.CT_INTERSECTION)
OPS = dict(move="dx dy", rotate="degrees", mirror="axis", scale="factor", align="anchor other",
           offset="distance", fillet="radius", **{k:"other" for k in BOOL})


def edit(groups, data, width, height):
    op, target = data["op"], data["target"]
    require(op in OPS and target in groups, "Unknown operation or target")
    fields(data, "op target result "+OPS[op])
    dest = name(data.get("result", target))
    require(dest == target or dest not in groups, "Result ID already exists")
    paths = groups[target]
    other = data.get("other")
    if other is not None or op in BOOL:
        require(other in groups and other != target, "Select a different second shape")
    if op in BOOL or op == "offset":
        a = rings(paths)
        if op == "offset":
            dist = num(data["distance"])
            require(abs(dist) >= .001 and len(a) == 1, "Offset one closed loop by at least .001 in")
            offset = pc.PyclipperOffset(arc_tolerance=S*TOL)
            offset.AddPath(a[0], pc.JT_ROUND, pc.ET_CLOSEDPOLYGON)
            result = offset.Execute(round(dist*S))
        else:
            result = boolean(a, rings(groups[other]), BOOL[op])
        require(result, "Empty result or collapsed contour")
        out = [poly([(x/S,y/S) for x,y in pts]) for pts in result]
        if dest == target and op in BOOL:
            del groups[other]
    elif op == "fillet":
        out = [fillet(p, data["radius"]) for p in paths]
    else:
        box = ep.bbox(paths)
        x, y = box.center.vec2
        t = Transform().translate(x, y)
        if op == "align":
            ref = ep.bbox(groups[other]) if other else None
            anchor = data["anchor"]
            require(anchor in ("left","right","top","bottom","center","center_x","center_y"), "Unknown anchor")
            x0,y0 = ref.extmin.vec2 if ref else (0,0)
            x1,y1 = ref.extmax.vec2 if ref else (width,height)
            dx = dict(left=x0-box.extmin.x,right=x1-box.extmax.x,center_x=(x0+x1)/2-x,center=(x0+x1)/2-x)
            dy = dict(bottom=y0-box.extmin.y,top=y1-box.extmax.y,center_y=(y0+y1)/2-y,center=(y0+y1)/2-y)
            t = t.translate(dx.get(anchor,0), dy.get(anchor,0))
        elif op == "move":
            t = t.translate(num(data["dx"]),num(data["dy"]))
        elif op == "rotate":
            t = t.rotate(math.radians(num(data["degrees"])))
        elif op == "scale":
            t = t.scale(num(data["factor"], .0001))
        else:
            require(data["axis"] in ("x","y"), "Expected mirror axis x or y")
            t = t.scale(1,-1) if data["axis"] == "x" else t.scale(-1,1)
        out = [mapped(p, t.translate(-x,-y)) for p in paths]
    groups[dest] = out
