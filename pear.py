"""Parametric pear with parallel cubic groove walls across the shoulders."""
import math
from ezdxf.math import Vec2
import ezdxf.path as ep
import pyclipper as pc
from curves import arc, boolean, num, require, rings, S

OUTLINE = [[0.5,11.6],
           [0.5,9.18,2.27,7.9,2.97,5.94],
           [3.46,4.568,3.68,3.71,5.01,3.6],
           [5.25,3.58,5.35,3.45,5.43,3.15],
           [5.64,2.3625,6.11,1,7.07,1],
           [7.57,1,7.94,1.38,7.94,1.86],
           [7.94,2.47,7.13,2.69,6.92,3.4],
           [6.843,3.66,7,3.75,7.27,3.81],
           [8.75,4.139,8.69,5.6,9.37,7.02],
           [10.05,8.44,11.5,9.72,11.5,11.73],
           [11.5,14.62,9.6,16.93,7.24,16.93],
           [6.66,16.93,6.33,16.78,5.94,16.78],
           [5.44,16.78,5.03,17,4.38,17],
           [2.23,17,0.5,14.7,0.5,11.6]]
BODY = OUTLINE[:3] + [[5.73545,3.54,6.55,3.65,7.27,3.81]] + OUTLINE[8:]


def sample(curve, t, distance):
    a,b,c,d = curve
    u = 1-t
    pos = a*u**3 + b*(3*t*u*u) + c*(3*t*t*u) + d*t**3
    vel = ((b-a)*(u*u) + (c-b)*(2*u*t) + (d-c)*(t*t))*3
    acc = ((c-b*2+a)*u + (d-c*2+b)*t)*6
    # Design is clockwise in Cartesian coordinates, so inward is to the right.
    scale = 1 + vel.det(acc)*distance/vel.magnitude**3
    require(scale > .001, "Groove turns inside out. Reduce inset or width.")
    return pos + vel.orthogonal(ccw=False).normalize()*distance, vel*scale


def cubic(curve, t):
    a,b,c,d = curve
    u = 1-t
    return a*u**3+b*(3*t*u*u)+c*(3*t*t*u)+d*t**3


def contour(rows, convert, distance=0):
    v = convert(*rows[0])
    path = None

    def trace(curve, a, b):
        p, dp = sample(curve, a, distance)
        q, dq = sample(curve, b, distance)
        length = (b-a)/3
        fit = (p, p+dp*length, q-dq*length, q)
        for t in (.125,.25,.5,.75,.875):
            if cubic(fit,t).distance(sample(curve,a+t*(b-a),distance)[0]) > .00008:
                require(b-a > 1/256, "Groove approximation exceeded tolerance")
                trace(curve,a,(a+b)/2)
                trace(curve,(a+b)/2,b)
                return
        path.curve4_to(q,fit[1],fit[2])

    for row in rows[1:]:
        curve = (v, *(convert(*row[i:i+2]) for i in (0,2,4)))
        if path is None:
            path = ep.Path(sample(curve,0,distance)[0])
        trace(curve,0,1)
        v = curve[-1]
    path.close()
    return path


def inside(inner, outer):
    # Require material on every side, including at the hanger and concave neck.
    guard = pc.PyclipperOffset(arc_tolerance=100)
    guard.AddPath(rings([outer])[0],pc.JT_ROUND,pc.ET_CLOSEDPOLYGON)
    safe = guard.Execute(-round(.001*S))
    require(safe and not boolean(rings([inner]),safe,pc.CT_DIFFERENCE), "Insufficient edge clearance")


def board(width, height, thickness, margin_x, margin_y, hole_diameter, groove_inset, groove_width, groove_depth):
    num(width,1,240)
    num(height,1,240)
    num(margin_x,0,100)
    num(margin_y,0,100)
    num(hole_diameter,0,100)
    num(groove_width,0,100)

    def convert(x,y):
        return Vec2(margin_x+(x-.5)*width/11,margin_y+(17-y)*height/16)

    outline = contour(OUTLINE, convert)
    paths = {"Profile":[outline]}
    if hole_diameter:
        r = hole_diameter/2
        hole = arc(*convert(7.045,1.894),r,r)
        inside(hole,outline)
        paths["Hanger"] = [hole]
    if groove_width:
        num(groove_inset,.002)
        num(groove_width,.002)
        require(.001 <= num(groove_depth) < thickness, "Groove depth must be less than stock thickness")
        outer = contour(BODY,convert,groove_inset)
        inner = contour(BODY,convert,groove_inset+groove_width)
        inside(outer,outline)
        inside(inner,outer)
        if hole_diameter:
            require(not boolean(rings([hole]),rings([outer]),pc.CT_INTERSECTION),"Groove overlaps hanger")
        paths.update(GrooveOuter=[outer],GrooveInner=[inner])
    return paths, width+2*margin_x, height+2*margin_y
