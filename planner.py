"""Reviewed toolpath schedules. The native host is the sole calculator."""
import asyncio
import hashlib
import time
import sqlite3
import bridge

ORDER=[bridge.PIN,"PILOT","DOWEL","MORTISE","HINGE_35MM","DADO","RABBET",bridge.PROFILE]
COLORS=["#136d9c","#727809","#365ba5","#bc733f","#7d4188","#108174","#ba5621","#283946"]

def schedule(c,project,sheet,profile_depth_inches):
    stock,rows=bridge.prepare(c,project,sheet)
    if profile_depth_inches is not None and not (
        .0001<=profile_depth_inches<=1 and round(profile_depth_inches,6)<round(stock[2],6)):
        raise ValueError("Choose a blind profile depth below stock thickness and at most one inch")
    grouped={}
    for idx,row in enumerate(rows,1):
        layer,depth,diameter,_=row.split(" ",3)
        if layer==bridge.PROFILE:
            if profile_depth_inches is None: continue
            depth=f"{profile_depth_inches:.6f}"
        if layer not in ORDER or float(depth)<.0001: raise ValueError("Unsupported operation or depth")
        grouped.setdefault((layer,depth,diameter),[]).append(idx)
    if not 1<=len(grouped)<=32: raise ValueError("Plan must contain 1 to 32 groups. Profiles need an explicit depth.")
    groups=[]
    lines=[]
    for layer,z,d in sorted(grouped,key=lambda k:(ORDER.index(k[0]),float(k[1]),float(k[2]))):
        ids=grouped[layer,z,d]
        kind="DRILL" if layer in bridge.DRILLS else "PROFILE" if layer==bridge.PROFILE else "POCKET"
        groups.append(dict(layer=layer,operation=kind,count=len(ids),depth_inches=float(z),
                           diameter_inches=float(d),vectors=ids))
        lines.append(f"{layer} {z} {d} {len(ids)}")
    key=f"{project}S{sheet}"
    review=hashlib.sha256("\n".join([key,str(stock),*rows,*lines]).encode()).hexdigest()[:20]
    return dict(sheet_key=key,review_id=review,stock_inches=stock,groups=groups),rows,lines

def render(plan,rows,path):
    w,h,t=plan["stock_inches"]
    parts=['''<!doctype html><meta charset="utf-8"><title>CarveLink | Toolpath review</title>
<style>body{font:16px/1.5 Segoe UI,sans-serif;color:#193b46;background:#f4f4ef;margin:3% auto;width:92%;max-width:1100px}
main{display:grid;grid-template-columns:40% 1fr;gap:4%}svg{max-height:75vh;width:100%}
table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:10px 5px;border-bottom:1px solid #bad0cd}
header{border-bottom:3px solid #108174;margin-bottom:24px}small{letter-spacing:1px}
@media(max-width:760px){main{display:block}}</style>
<header><small>CARVELINK / OPERATOR REVIEW</small><h1>Blind toolpath plan</h1></header>''',
           f'<main><svg viewBox="0 0 {w} {h}"><rect width="{w}" height="{h}" fill="white"/>']
    active={n for group in plan["groups"] for n in group["vectors"]}
    for n,row in enumerate(rows,1):
        layer,_,_,coords=row.split(" ",3)
        points=" ".join(f"{a},{h-float(b):.6f}" for a,b in (p.split(",") for p in coords.split()))
        color=COLORS[ORDER.index(layer)] if n in active else "#b5c0bd"
        parts.append(f'<polygon points="{points}" stroke="{color}" fill="none" stroke-width=".08"><title>{n} {layer}</title></polygon>')
    parts.append(f'''</svg><div><b>{plan["sheet_key"]}</b><p>{w:g} x {h:g} x {t:g} inches</p>
<table><tr><th>Order / layer<th>Vectors<th>Depth (in)<th>Tool dia. (in)</tr>''')
    for i,g in enumerate(plan["groups"],1):
        layer=g["layer"]
        parts.append(f'''<tr><td style="color:{COLORS[ORDER.index(layer)]}">{i}. {layer}<br>{g["operation"]}
<td>{g["count"]}<td>{g["depth_inches"]:.6f}<td>{g["diameter_inches"]:.6f}</tr>''')
    parts.append(f'''</table><p>Review ID {plan["review_id"]}</p>
<p>Gray outlines are excluded. This drawing shows selected geometry and order only.
Approve each tool locally. Check feeds, speeds, drill tip, workholding, and the calculated paths
in VCarve simulation before machining.</p></div></main>''')
    path.write_text("".join(parts),encoding="utf8")

def imported(c,project,sheet,rows):
    job=c.inspect_job()
    bridge.require_job(job)
    key=f"{project}S{sheet}"
    if job["sheet_key"]!=key or job["blank"] or job["selected"] or job["toolpaths"]:
        raise ValueError("Inspect the matching imported job with no selection or existing toolpaths")
    record=c.home/f"active-v{bridge.PROTO}.txt"
    if not record.exists(): raise ValueError("Missing import record")
    header,*items=record.read_text().splitlines()
    if header.split()[0]!=key or [row.partition(" ")[2] for row in items]!=rows:
        raise ValueError("The project or cutter differs from the last import")
    return f"{key} {job['signature']}"

def register(c):
    @c.app.tool()
    def plan_toolpaths(project:str,sheet:int,profile_depth_inches:float|None=None)->dict:
        """Preview ordered drilling and pockets. Outside profiles are optional and blind. No queue changes."""
        plan,rows,_=schedule(c,project,sheet,profile_depth_inches)
        path=c.projects/project/f"review-{sheet}-{plan['review_id']}.html"
        render(plan,rows,path)
        return dict(plan,preview=str(path))

    @c.app.tool()
    def stage_toolpaths(project:str,sheet:int,review_id:str,profile_depth_inches:float|None=None)->str:
        """Queue the reviewed schedule after operator review. Each tool must be approved in VCarve."""
        plan,rows,lines=schedule(c,project,sheet,profile_depth_inches)
        if review_id!=plan["review_id"]: raise ValueError("Plan changed. Review again.")
        target=imported(c,project,sheet,rows)
        c.queue_text("\n".join([f"BATCH {target} {len(lines)}",*lines]))
        return "Run CarveLink and approve each matching tool. Preview in VCarve."

    @c.app.tool()
    def undo_import(project:str,sheet:int,confirmed:bool=False)->str:
        """Queue removal of the last unchanged import after explicit confirmation. Requires zero toolpaths."""
        if not confirmed: raise ValueError("Confirm removal of these imported vectors first")
        _,rows=bridge.prepare(c,project,sheet)
        target=imported(c,project,sheet,rows)
        c.queue_text("UNDO "+target)
        return "Run CarveLink to remove the verified imported vectors. Empty layers remain."

    @c.app.tool()
    async def wait_for_job(after:float,timeout_seconds:float=10)->dict:
        """Wait up to 30 seconds for a gadget snapshot newer than inspect_job.modified. Does not start the host."""
        if not 0<=timeout_seconds<=30: raise ValueError("Timeout must be 0 to 30 seconds")
        end=time.monotonic()+timeout_seconds
        while True:
            try:
                job=c.inspect_job()
                if job.get("modified",0)>after: return job
            except ValueError:
                pass  # The gadget may still be writing.
            if time.monotonic()>=end: return {"status":"timeout"}
            await asyncio.sleep(.15)

def lookup(db,limit,offset):
    if not 1<=limit<=500 or offset<0: raise ValueError("Check limit and offset")
    query="""SELECT g.id,g.tool_type,g.units,g.diameter,g.num_flutes,
        COALESCE(NULLIF(t.name,''),g.name_format) AS name,
        m.name AS material,r.name AS machine,d.feed_rate,d.rate_units,d.plunge_rate,
        d.spindle_speed,d.stepdown,d.length_units
        FROM tool_geometry g
        LEFT JOIN tool_tree_entry t ON t.tool_geometry_id=g.id
        LEFT JOIN tool_entity e ON e.tool_geometry_id=g.id
        LEFT JOIN tool_cutting_data d ON d.id=e.tool_cutting_data_id
        LEFT JOIN material m ON m.id=e.material_id
        LEFT JOIN machine r ON r.id=e.machine_id
        ORDER BY g.id,m.name,r.name,d.id LIMIT ? OFFSET ?"""
    try:
        rows=db.execute(query,(limit,offset))
    except sqlite3.OperationalError:
        rows=db.execute("SELECT id,tool_type,units,diameter,num_flutes FROM tool_geometry ORDER BY id LIMIT ? OFFSET ?",(limit,offset))
    result=[]
    for row in rows:
        item=dict(row)
        if not item.get("name") or "{" in item["name"]:
            kind={0:"Ball nose",1:"End mill"}.get(item["tool_type"],f"Tool type {item['tool_type']}")
            unit={0:"mm",1:"in"}.get(item["units"],"native units")
            item["name"]=f"{kind} {item['diameter']} {unit}"
        result.append(item)
    return result
