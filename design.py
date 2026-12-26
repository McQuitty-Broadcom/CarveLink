"""Geometry is in inches, measured from the lower left of each blank."""
import math
from dataclasses import dataclass
from pathlib import Path
import csv
import json
import uuid

@dataclass
class Part:
    name: str
    width: float
    height: float
    quantity: int = 1

def positive(*values):
    if not all(math.isfinite(x) and 0 < x <= 1000 for x in values):
        raise ValueError("Dimensions must be positive and at most 1000 inches")

def case(w,h,d,t,shelves):
    positive(w,h,d,t,w-2*t,d-t,h-(2+shelves)*t)
    if not 0 <= shelves <= 30:
        raise ValueError("Choose 0 to 30 fixed shelves")
    return [Part("Side",d-t,h,2),Part("TopBottom",w-2*t,d-t,2),
            Part("Back",w,h)] + ([Part("Shelf",w-2*t,d-t,shelves)] if shelves else [])

def nest(parts,w,h,g):
    """Try row and column layouts and choose the fewest sheets without rotating grain."""
    positive(w,h,g)
    if not parts or any(not 1 <= p.quantity <= 500 for p in parts) or sum(p.quantity for p in parts)>1000:
        raise ValueError("Choose 1 to 1000 panels and at most 500 of each")
    for p in parts:
        positive(p.width,p.height)
        if p.width+2*g>w or p.height+2*g>h:
            raise ValueError(f"{p.name} exceeds sheet with margins. Rotate manually or change stock.")

    def pack(columns,sort):
        across,along=(h,w) if columns else (w,h)
        shelves=[]
        pages=[]
        for p in sorted(parts,key=sort,reverse=True):
            a,b=(p.height,p.width) if columns else (p.width,p.height)
            for _ in range(p.quantity):
                candidates=[]
                for i,rows in enumerate(shelves):
                    for j,(used,base,span) in enumerate(rows):
                        if b<=span and used+a+g<=across:
                            candidates.append((i,used,base,j))
                    base=rows[-1][1]+rows[-1][2]+g
                    if base+b+g<=along:
                        candidates.append((i,g,base,len(rows)))
                if candidates:
                    i,u,v,j=min(candidates)
                else:
                    i,u,v,j=len(pages),g,g,0
                    pages.append([])
                    shelves.append([])
                if j==len(shelves[i]):
                    shelves[i].append([u,v,b])
                shelves[i][j][0]+=a+g
                x,y=(v,u) if columns else (u,v)
                right,top=x+p.width,y+p.height
                pages[i].append((p.name,[(x,y),(right,y),(right,top),(x,top)]))
        return pages
    options=[pack(False,lambda p:p.height),pack(True,lambda p:p.width),
             pack(True,lambda p:(p.height,p.width)),pack(False,lambda p:(p.width,p.height))]
    return min(options,key=lambda pages:(len(pages),sum(max(pts[2][1] for _,pts in page) for page in pages)))


def save(root,pages,w,h,t,notes="",operations=None,diameter=None):
    from checks import check,defaults,OUT
    positive(w,h,t)
    if operations is None: operations=[defaults(page) for page in pages]
    if len(operations)!=len(pages): raise ValueError("Missing sheet operations")
    for page,meta in zip(pages,operations):
        for name,points in page:
            if not name.isascii() or not name.isalnum() or len(name)>32:
                raise ValueError("Use short alphanumeric part names")
        check(page,meta,w,h,t,diameter)
    key=uuid.uuid4().hex[:16]
    folder=root/key
    folder.mkdir(parents=True)
    with (folder/"parts.csv").open("w",newline="",encoding="utf-8") as f:
        out=csv.writer(f)
        out.writerow(["sheet","part","x","y","width","height"])
        for i,page in enumerate(pages,1):
            svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}in" height="{h}in" viewBox="0 0 {w} {h}">']
            dxf="0 SECTION 2 HEADER 9 $ACADVER 1 AC1009 0 ENDSEC 0 SECTION 2 ENTITIES "
            for (name,points),m in zip(page,operations[i-1]):
                op=m["op"]
                xs,ys=zip(*points)
                if not name.isascii() or not name.isalnum() or len(name)>32:
                    raise ValueError("Use short alphanumeric part names")
                if not 3<=len(points)<=9999 or any(not(0<=x<=w and 0<=y<=h) for x,y in points):
                    raise ValueError("Check polygon size and stock bounds")
                if op==OUT: out.writerow([i,name,min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys)])
                coords=" ".join(f"{x},{h-y}" for x,y in points)
                color="black" if op==OUT else "#007d89"
                svg.append(f'<polygon points="{coords}" fill="none" stroke="{color}" stroke-width="0.02"/>')
                if op in ("SHELF_PIN_5MM","HINGE_35MM","DOGBONE","DOWEL","PILOT"):
                    x,y=(min(xs)+max(xs))/2,(min(ys)+max(ys))/2
                    r=(max(xs)-min(xs))/2
                    dxf+=f"0 CIRCLE 8 {op} 10 {x} 20 {y} 30 0 40 {r} "
                    continue
                dxf+=f"0 POLYLINE 8 {op} 66 1 70 1 10 0 20 0 30 0 "
                for x,y in points:
                    dxf+=f"0 VERTEX 8 {op} 10 {x} 20 {y} 30 0 "
                dxf+=f"0 SEQEND 8 {op} "
            (folder/f"{i}.svg").write_text("\n".join(svg+["</svg>"]))
            (folder/f"{i}.dxf").write_text((dxf+"0 ENDSEC 0 EOF ").replace(" ","\n"))
    (folder/"plan.json").write_text(json.dumps([w,h,t,pages,operations,notes,diameter]))
    (folder/"assembly.txt").write_text(f"Stock {w} x {h} x {t} inches. Check actual thickness and cutter clearance.\n"+notes)
    with (folder/"operations.csv").open("w",newline="",encoding="utf-8") as f:
        out=csv.writer(f)
        out.writerow(["sheet","vector","name","operation","parent","depth_in","center_x","center_y"])
        for i,(page,meta) in enumerate(zip(pages,operations),1):
            for j,((name,p),m) in enumerate(zip(page,meta),1):
                x,y=zip(*p)
                out.writerow([i,j,name,m["op"],m.get("parent",""),m.get("depth",""),(min(x)+max(x))/2,(min(y)+max(y))/2])
    from report import write_overview
    write_overview(folder,pages,w,h,t,notes,operations)
    return dict(overview=str(folder/"overview.html"),project=key,sheets=len(pages),directory=str(folder))
