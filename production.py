"""Multi-cabinet plans and stock accounting."""
import csv,json,math,re,uuid,fronts,sys
from collections import Counter
from contextlib import contextmanager
from html import escape
from typing import Literal
import segno
from pydantic import BaseModel,ConfigDict,Field
from assembly import render
from studio import load
from design import save,positive
from installer import write_atomic
from checks import bounds,OUT

def uid(): return uuid.uuid4().hex[:16]

class Stock(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    material:str=Field(default="Plywood",pattern=r"^[A-Za-z0-9][ A-Za-z0-9._-]{0,39}$")
    width:float=Field(gt=0,le=1000)
    height:float=Field(gt=0,le=1000)
    thickness:float=Field(gt=0,le=1000)
    quantity:int=Field(default=1,ge=1,le=100)
    remnant:bool=False

class Placement(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    cabinet_id:str
    x:float=0
    y:float=0
    z:float=0
    angle:Literal[0,90,180,270]=0

@contextmanager
def stock_file(c):
    root=c.projects/"Production"
    root.mkdir(exist_ok=True,parents=True)
    # A process-owned byte lock survives neither a crash nor a killed host.
    # Keep the same file in place so competing clients always lock the same inode.
    handle=(root/"inventory.lock").open("a+b")
    try:
        if sys.platform=="win32":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError as exc:
        handle.close()
        raise ValueError("Inventory busy or inaccessible. Wait for the other writer and retry.") from exc
    try:
        path=root/"inventory.json"
        stock=json.loads(path.read_text()) if path.exists() else dict(revision=0,items=[])
        before=json.dumps(stock)
        yield stock
        if json.dumps(stock)!=before:
            stock["revision"]+=1
            write_atomic(path,json.dumps(stock,indent=2).encode())
    finally:
        handle.close()

def validate_layout(c,placements):
    if not 1<=len(placements)<=80: raise ValueError("Supply 1 to 80 cabinet positions")
    layout=[]
    boxes=[]
    for item in placements:
        p=Placement.model_validate(item)
        job=load(c,p.cabinet_id)
        s=job["settings"]
        w,h,d=s["width"],s["height"],s["depth"]
        extra=s["thickness"]*(int(s["frame"])+int(s["doors"]=="overlay" or "drawers" in job))
        left,right=fronts.extensions(s)
        span=w+left+right
        x,y,z=p.x,p.y,p.z
        a,b=(span,d+extra) if p.angle%180==0 else (d+extra,span)
        box=(x,y,z,x+a,y+h,z+b)
        for k,q in enumerate(boxes,1):
            if all(min(box[i+3],q[i+3])-max(box[i],q[i])>1e-6 for i in range(3)):
                raise ValueError(f"Cabinet {len(boxes)+1} overlaps cabinet {k}")
        boxes.append(box)
        dx,dz={0:(left,extra),90:(d,left),180:(w+right,d),270:(extra,w+right)}[p.angle]
        layout.append((job,x+dx,y,z+dz,p.angle))
    return layout,boxes

def clearances(layout,boxes):
    """Bounding volumes for ideal front-edge pivots and full nominal slide travel."""
    warnings=[]
    moving=[]
    for i,(job,x,y,z,angle) in enumerate(layout,1):
        s=job["settings"]
        t=s["thickness"]
        def zone(label,start,base,width,height,front,reach):
            coords=[]
            for a in (start,start+width):
                for b in (front-reach,front):
                    u,v={0:(a,b),90:(-b,a),180:(-a,-b),270:(b,-a)}[angle]
                    coords.append((x+u,z+v))
            xs,zs=zip(*coords)
            moving.append((i,label,(min(xs),y+base,min(zs),max(xs),y+base+height,max(zs))))
        if "doors" in job:
            spec=job.get("door_spec") or fronts.doors_from_legacy(s,job["kind"])
            a=spec["width"]
            face=-t*(s["frame"]+(s["doors"]=="overlay"))
            for side,start in (("left",spec["x"]),("right",spec["x"]+a+s["reveal"])):
                zone(side+" door",start,spec["y"],a,spec["height"],face,math.hypot(a,t))
        for k,row in enumerate(job.get("drawers",[]),1):
            zone(f"drawer {k}",s["reveal"],row["y"],s["width"]-2*s["reveal"],row["height"],-t,s["slide_length"])
    def overlap(p,q):
        return all(min(p[k+3],q[k+3])-max(p[k],q[k])>1e-6 for k in range(3))
    for k,(i,label,p) in enumerate(moving):
        for j,q in enumerate(boxes,1):
            if i!=j and overlap(p,q): warnings.append(f"C{i} {label} may hit C{j}")
        for j,other,q in moving[:k]:
            if i!=j and overlap(p,q): warnings.append(f"C{i} {label} and C{j} {other} may interfere when open together")
    return warnings

def panels(c,layout):
    pieces=[]
    for cab,(job,*_) in enumerate(layout,1):
        s=job["settings"]
        for section in ("case","back","frame","doors","panels","boxes","fronts","trim"):
            if section not in job: continue
            _,_,t,pages,_,ops,_,dia=c.details(job[section]["project"],1)
            for page,meta in zip(pages,ops):
                for idx,((name,pts),m) in enumerate(zip(page,meta),1):
                    if m["op"]!=OUT: continue
                    x,y,r,u=bounds(pts)
                    rotate=name in ("Rail","Stretcher","Fixed","Bottom","Top","Adjustable","Kick","DoorRail","ToeSkin") or (section=="boxes" and name.startswith(("Side","End")))
                    group=[]
                    for k,((label,poly),op) in enumerate(zip(page,meta),1):
                        if k==idx or op.get("parent")==idx:
                            local=[(u-b,a-x) if rotate else (a-x,b-y) for a,b in poly]
                            group.append((label,local,op))
                    profile=job.get("material_profile",{})
                    is_back=t==s["back"] and t!=s["thickness"] or section=="back"
                    catalog=profile.get("back_sheet_price" if is_back else "price_per_sheet",0) if t in (s["thickness"],s["back"]) else 0
                    pieces.append(dict(cab=cab,name=name,data=group,w=u-y if rotate else r-x,h=r-x if rotate else u-y,
                        stock=(s["material"],t,dia),gap=max(s["gap"],2*dia+.0625),back=is_back,catalog=catalog))
    return sorted(pieces,key=lambda a:(a["stock"],-a["h"],-a["w"]))

def pack(items,inventory,width,height):
    available=sorted(inventory,key=lambda i:(not i["remnant"],i["width"]*i["height"]))
    pages=[]
    for item in items:
        material,t,dia=item["stock"]
        a,b,g=item["w"],item["h"],item["gap"]
        options=[]
        for j,page in enumerate(pages):
            if page["stock"]!=item["stock"]: continue
            for k,(x,y,w,h) in enumerate(page["free"]):
                if a+2*g<=w+1e-7 and b+2*g<=h+1e-7:
                    options.append((w*h-a*b,j,k))
        if options:
            _,j,k=min(options)
            page=pages[j]
        else:
            stock=next((s for s in available if s["material"]==material and s["thickness"]==t and
                        s["width"]>=a+2*g and s["height"]>=b+2*g),None)
            if stock:
                available.remove(stock)
                sw,sh=stock["width"],stock["height"]
            else:
                sw,sh=width,height
                if sw<a+2*g or sh<b+2*g: raise ValueError(f"{item['name']} exceeds stock with grain along Y")
            page=dict(stock=item["stock"],width=sw,height=sh,stock_id=stock["id"] if stock else None,
                      free=[(0,0,sw,sh)],pieces=[])
            pages.append(page)
            k=0
        x,y,w,h=page["free"].pop(k)
        page["pieces"].append((item,x+g,y+g))
        page["free"].extend([(x+a+2*g,y,w-a-2*g,b+2*g),(x,y+b+2*g,w,h-b-2*g)])
    return pages

def sheets(c,pages,key,price,backprice):
    result=[]
    labels=[]
    for i,page in enumerate(pages,1):
        pg,ops=[],[]
        material,t,dia=page["stock"]
        cabinets=set()
        for part,x,y in page["pieces"]:
            cab=part["cab"]
            cabinets.add(cab)
            index=len(pg)+1
            for name,poly,m in part["data"]:
                pg.append((f"C{cab}{name}",[(a+x,b+y) for a,b in poly]))
                ops.append(dict(m,parent=index) if "parent" in m else m)
            labels.append((f"CL-{key}-{i}-{index}",cab,i,index,part["name"],part["w"],part["h"],t,material))
        out=save(c.projects,[pg],page["width"],page["height"],t,
                 f"Kitchen {key}, stock {i}. Grain runs along Y. Match C numbers to assembly guide.",[ops],dia)
        override=backprice if all(p["back"] for p,_,_ in page["pieces"]) else price
        rates={p["catalog"] for p,_,_ in page["pieces"] if p["catalog"]}
        if not page["stock_id"] and not override and len(rates)>1:
            raise ValueError(f"Conflicting catalog prices for {material}. Supply a sheet price.")
        cost=0 if page["stock_id"] else override or next(iter(rates),0)
        result.append(dict(project=out["project"],stock_id=page["stock_id"],material=material,thickness=t,
                           width=page["width"],height=page["height"],cabinets=sorted(cabinets),cost=cost,
                           offcut_candidates=[dict(x=x,y=y,width=w,height=h) for x,y,w,h in page["free"] if min(w,h)>=6]))
    return result,labels
def documents(folder,layout,boxes,labels,result):
    render(folder/"assembly.html",layout)
    style="""<!doctype html><meta charset=utf-8><style>body{font:16px/1.5 Segoe UI,sans-serif;color:#173842;margin:3% auto;width:92%;max-width:1150px}
    h1,h2{color:#156459}th,td{padding:9px;border-bottom:1px solid #ddd;text-align:left}table{width:100%;border-collapse:collapse}
    a{color:#17655f}main{display:flex;flex-wrap:wrap}section{width:3.4in;height:1.5in;box-sizing:border-box;border:1px dashed #999;padding:.1in;break-inside:avoid;font-size:13px}
    section svg{float:right;width:1.15in;height:1.15in}small{font:11px monospace} @media print{body{width:100%;margin:0}}</style>"""
    out=[style,"<title>CarveLink labels</title><main>"]
    for code,cab,i,index,name,w,h,t,material in labels:
        qr=segno.make_qr(code,error="m").svg_inline(scale=3,omitsize=True)
        out.append(f'<section>{qr}<b>C{cab} / {name}</b><br>Sheet {i} &middot; vector {index}<br>{w:.6g} x {h:.6g} x {t:g} in<br>{escape(material)} &middot; grain Y<br><small>{code}</small></section>')
    (folder/"labels.html").write_text("".join(out)+"</main>",encoding="utf8")
    with (folder/"parts.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["QR","cabinet","sheet","vector","part","width","height","thickness","material"])
        writer.writerows(labels)
    with (folder/"hardware.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["hardware","quantity","unit cost"])
        for name,n in result["hardware"].items(): writer.writerow([name,n,result["prices"].get(name,"unpriced")])
    review="<h2>Opening clearance</h2><p>Approximate 90 degree swing and full extension. Check walls, handles, actual hardware and appliance clearances separately.</p>"
    review+="".join(f"<p>{escape(msg)}</p>" for msg in result["clearance_warnings"]) or "<p>No cabinet conflicts detected.</p>"
    out=[style,"<title>Cabinet layout</title><h1>Plan and elevation</h1>",review]
    for axis,title in [(2,"Plan view"),(1,"Front elevation")]:
        l=min(b[0] for b in boxes)-4
        x=max(b[3] for b in boxes)+4
        low=min(b[axis] for b in boxes)-4
        top=max(b[axis+3] for b in boxes)+4
        out.append(f'<h2>{title}</h2><svg viewBox="{l} 0 {x-l} {top-low}" style="max-height:55vh;width:100%">')
        for i,b in enumerate(boxes,1):
            a,v=b[3]-b[0],b[axis+3]-b[axis]
            color="#edbd86" if layout[i-1][0]["kind"] in fronts.BASE else "#74b4ae"
            out.append(f'<rect x="{b[0]}" y="{top-b[axis+3]}" width="{a}" height="{v}" fill="{color}" fill-opacity=".6" stroke="#193945" stroke-width=".16"/><text x="{b[0]+1}" y="{top-b[axis+3]+3}" font-size="2">C{i}</text>')
        out.append("</svg>")
    out.append("<table><tr><th>Cabinet<th>Origin X / Y / Z (in)<th>Rotation<th>Case (in)")
    for i,((job,_,_,_,angle),b) in enumerate(zip(layout,boxes),1):
        s=job["settings"]
        out.append(f'<tr><td>C{i} {job["kind"]}<td>{b[0]:g} / {b[1]:g} / {b[2]:g}<td>{angle}&deg;<td>{s["width"]:g} x {s["height"]:g} x {s["depth"]:g}')
    (folder/"layout.html").write_text("".join(out)+"</table>",encoding="utf8")
    out=[style,f'<title>CarveLink build {result["id"]}</title><h1>Kitchen build &middot; {result["parts"]} parts</h1>']
    for name in ("layout.html","assembly.html","labels.html","parts.csv","hardware.csv"):
        out.append(f'<a href="{name}">{name}</a> &nbsp; ')
    out.append(review)
    if result["unpriced_sheets"]:
        out.append("<p>Missing purchase prices for sheets "+", ".join(map(str,result["unpriced_sheets"]))+". These cost zero in the estimate.</p>")
    out.append("<h2>Estimated new spending</h2>")
    for name,v in result["costs"].items(): out.append(f"{name.title()} &#36;{v:,.2f} &nbsp; ")
    out.append("<p>Existing stock is counted at zero purchase cost. Unpriced hardware is excluded. Confirm sizes and hardware quantities.</p><table><tr><th>Item<th>Quantity<th>Unit price")
    for name,n in result["hardware"].items():
        out.append(f'<tr><td>{name}<td>{n}<td>{result["prices"].get(name,"unpriced")}')
    out.append("</table><h2>Stock schedule</h2><table><tr><th>Sheet<th>Material<th>Size (in)<th>Source<th>Cutting files")
    for i,s in enumerate(result["sheets"],1):
        out.append(f'<tr><td>{i}<td>{escape(s["material"])}<td>{s["width"]} x {s["height"]} x {s["thickness"]}<td>{s["stock_id"] or "Buy"}<td><a href="../../{s["project"]}/overview.html">{s["project"]}</a>')
    (folder/"report.html").write_text("".join(out)+"</table>",encoding="utf8")

def register(c):
    @c.app.tool()
    def stock_inventory(add:list[dict]|None=None,remove_ids:list[str]|None=None)->dict:
        """List stock or record measured sheets and remnants. Supply width, height, thickness in inches, material, quantity and remnant. Grain along height."""
        with stock_file(c) as stock:
            remove=set(remove_ids or [])
            if remove-{i["id"] for i in stock["items"]}: raise ValueError("Unknown stock ID")
            stock["items"]=[i for i in stock["items"] if i["id"] not in remove]
            for entry in add or []:
                spec=Stock(**entry)
                for _ in range(spec.quantity):
                    stock["items"].append(dict(id=uid(),**spec.model_dump(exclude={"quantity"})))
        return stock

    @c.app.tool()
    def check_clearances(placements:list[dict])->dict:
        """Check cabinet overlap and approximate 90 degree door swing and full drawer travel. Use plan_kitchen positions. Verify hardware, walls and handles separately."""
        layout,boxes=validate_layout(c,placements)
        return dict(bounds=boxes,clearance_warnings=clearances(layout,boxes))

    @c.app.tool()
    def plan_kitchen(placements:list[dict],sheet_width:float=48,sheet_height:float=96,
                     price_per_sheet:float=0,back_sheet_price:float=0,hardware_prices:dict[str,float]|None=None,
                     labor_hours:float=0,hourly_rate:float=0)->dict:
        """Place design_cabinet IDs with cabinet_id, x right, y up, z depth (inches at bounding-box minimum), angle 0/90/180/270. Plan only."""
        positive(sheet_width,sheet_height)
        prices=hardware_prices or {}
        if any(not 0<=p<=1e7 for p in (price_per_sheet,back_sheet_price,labor_hours,hourly_rate,*prices.values())):
            raise ValueError("Check hours and prices")
        layout,boxes=validate_layout(c,placements)
        stock=stock_inventory()
        key=uid()
        folder=c.projects/"Production"/key
        folder.mkdir()
        pages=pack(panels(c,layout),stock["items"],sheet_width,sheet_height)
        records,labels=sheets(c,pages,key,price_per_sheet,back_sheet_price)
        hardware=Counter()
        for job,*_ in layout: hardware.update(job["hardware"])
        costs=dict(labor=round(labor_hours*hourly_rate,2),material=round(sum(p["cost"] for p in records),2),
                   hardware=round(sum(prices.get(n,0)*count for n,count in hardware.items()),2))
        costs["total"]=round(sum(costs.values()),2)
        result=dict(id=key,revision=stock["revision"],placements=placements,hardware=dict(hardware),
                    prices=prices,unpriced=[k for k,n in hardware.items() if n and k not in prices],costs=costs,
                    clearance_warnings=clearances(layout,boxes),
                    unpriced_sheets=[i for i,p in enumerate(records,1) if not p["stock_id"] and not p["cost"]],
                    sheets=records,parts=len(labels),shopping=str(folder/"hardware.csv"),cutlist=str(folder/"parts.csv"))
        result.update({k:str(folder/(k+".html")) for k in ("report","labels","assembly","layout")})
        documents(folder,layout,boxes,labels,result)
        write_atomic(folder/"plan-kitchen.json",json.dumps(result,indent=2).encode())
        return result

    @c.app.tool()
    def commit_stock(plan_id:str,confirmed:bool=False,measured_remnants:list[dict]|None=None)->dict:
        """After cutting, confirm consumption and optionally add actual measured remnants. A changed inventory requires replanning."""
        if not confirmed or not re.fullmatch("[0-9a-f]{16}",plan_id): raise ValueError("Confirm use of this plan")
        plan=json.loads((c.projects/"Production"/plan_id/"plan-kitchen.json").read_text())
        used={s["stock_id"] for s in plan["sheets"] if s["stock_id"]}
        with stock_file(c) as stock:
            if stock["revision"]!=plan["revision"] or used-{i["id"] for i in stock["items"]}:
                raise ValueError("Inventory has changed. Replan before committing.")
            stock["items"]=[s for s in stock["items"] if s["id"] not in used]
            for obj in measured_remnants or []:
                spec=Stock(**(obj|{"remnant":True}))
                for _ in range(spec.quantity):
                    stock["items"].append(dict(id=uid(),**spec.model_dump(exclude={"quantity"})))
            stock["last_commit"]=plan_id
        return stock
