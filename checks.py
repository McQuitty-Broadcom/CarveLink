"""Dimensions in inches. Quantize to the same precision used by the bridge."""
import math
import pyclipper as pc
from collections import Counter

SCALE = 1000000
OUT = "PROFILE_OUTSIDE"
OPS = {OUT, "PROFILE_INSIDE", "DADO", "RABBET", "SHELF_PIN_5MM", "HINGE_35MM", "DOGBONE", "DOWEL", "PILOT", "MORTISE", "REFERENCE"}

def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

def ring(points,w,h):
    if not 3 <= len(points) <= 9999:
        raise ValueError("Expected 3 to 9999 points")
    if any(not (0 <= x <= w and 0 <= y <= h) for x,y in points):
        raise ValueError("Check stock bounds")
    p=[(round(x*SCALE),round(y*SCALE)) for x,y in points]
    if p[0]==p[-1]: p.pop()
    n=len(p)
    if n<3 or len(set(p))!=n or abs(pc.Area(p))<1:
        raise ValueError("Duplicate point or zero area")
    edges=[]
    for i,a in enumerate(p):
        b,c=p[(i+1)%n],p[i-1]
        if not cross(c,a,b) and sum((a[j]-c[j])*(b[j]-a[j]) for j in (0,1))<=0:
            raise ValueError("Backtracking edge")
        edges.append((min(a[0],b[0]),max(a[0],b[0]),min(a[1],b[1]),max(a[1],b[1]),i,a,b))
    active=[]
    for x,r,y,t,i,a,b in sorted(edges):
        active=[e for e in active if e[0]>=x]
        for _,bottom,top,j,c,d in active:
            if bottom>t or top<y or abs(i-j) in (1,n-1): continue
            if cross(a,b,c)*cross(a,b,d)<=0 and cross(c,d,a)*cross(c,d,b)<=0:
                raise ValueError("Self-intersecting contour")
        active.append((r,y,t,i,a,b))
    return p

def bounds(p):
    x,y=zip(*p)
    return min(x),min(y),max(x),max(y)

def overlap(a,b,gap=0):
    x,y,r,t=bounds(a)
    l,k,u,v=bounds(b)
    if max(l-r,x-u,k-t,y-v)>gap: return False
    if gap:
        o=pc.PyclipperOffset(2,10)
        o.AddPath(a,pc.JT_ROUND,pc.ET_CLOSEDPOLYGON)
        expanded=o.Execute(gap+12)
    else:
        expanded=[a]
    clip=pc.Pyclipper()
    clip.AddPaths(expanded,pc.PT_SUBJECT,True)
    clip.AddPath(b,pc.PT_CLIP,True)
    return bool(clip.Execute(pc.CT_INTERSECTION))

def check(page,meta,w,h,t,diameter=None):
    if len(meta)!=len(page) or not 1<=len(page)<=2000:
        raise ValueError("Invalid operation count")
    if sum(len(p) for _,p in page)>150000: raise ValueError("Too many vertices")
    if diameter is not None and not 0<diameter<=1000: raise ValueError("Invalid cutter diameter")
    gap=math.ceil((diameter or 0)*SCALE)
    parts=[]
    features=[]
    for i,((name,p),m) in enumerate(zip(page,meta),1):
        poly=ring(p,w,h)
        op=m["op"]
        if op not in OPS: raise ValueError("Unknown operation")
        if op==OUT:
            a,b,c,d=bounds(poly)
            if min(a,b,w*SCALE-c,h*SCALE-d)<gap:
                raise ValueError(f"Part {i}: cutter extends beyond stock")
            for j,other in parts:
                if overlap(poly,other,gap):
                    raise ValueError(f"Parts {j} and {i} overlap or lack cutter clearance")
            parts.append((i,poly))
        elif op!="REFERENCE":
            if not 0<m.get("depth",0)<t: raise ValueError(f"Feature {i}: invalid blind depth")
            features.append((i,poly,m))
    owners=dict(parts)
    for i,p,m in features:
        owner=owners.get(m.get("parent"))
        if not owner: raise ValueError(f"Feature {i} needs an outside part")
        clip=pc.Pyclipper()
        clip.AddPath(p,pc.PT_SUBJECT,True)
        clip.AddPath(owner,pc.PT_CLIP,True)
        if clip.Execute(pc.CT_DIFFERENCE): raise ValueError(f"Feature {i} outside parent")
        if m['op'] in ('DADO','RABBET','MORTISE') and gap:
            x,y,r,u=bounds(p)
            if min(r-x,u-y)<gap: raise ValueError("Pocket narrower than cutter")
        for j,q,_ in features:
            if j>=i: break
            if overlap(p,q): raise ValueError(f"Features {j} and {i} intersect")
    return dict(Counter(m['op'] for m in meta))

def defaults(page):
    return [{"op":OUT} for _ in page]
