"""Offline cabinet assembly viewer. Coordinates are width, height, depth."""
import json,fronts
from html import escape
from pathlib import Path

def boards(job):
    s=job["settings"]
    w,h,d,t,b=[s[k] for k in ("width","height","depth","thickness","back")]
    base=job["kind"] in fronts.BASE
    toe=s["toe_height"] if base else 0
    length=d-b
    low=toe+.25 if base else t
    high=h-t if base else h-2*t-s["fit"]
    j=s["dado_depth"]
    span=w-2*t
    parts=[]
    def box(name,x,y,z,a,v,u,color="#ddb583"):
        parts.append([name,x,y,z,a,v,u,color])
    for x in (0,w-t):
        side=d if s["rabbet_depth"] else length
        box("Side",x,toe,0,t,h-toe,side)
        if toe: box("Side foot",x,0,s["toe_depth"],t,toe,side-s["toe_depth"])
    box("Bottom",t-j,low,0,span+2*j,t,length)
    if base:
        box("Kick",t,0,s["toe_depth"],span,toe,t,"#9c7852")
        for z in [0,length-4]: box("Stretcher",t,h-t,z,span,t,4)
    else: box("Top",t-j,high,0,span+2*j,t,length)
    over=s["rabbet_depth"]
    if "back" in job: box("Back",t-over if over else 0,toe,length,span+2*over if over else w,h-toe,b,"#bfa47f")
    n=s["shelves"]
    adjust=bool(s["holes_per_row"])
    setback=t+s["reveal"] if s["doors"]=="inset" and not s["frame"] else 0
    start=low+t+s["fit"]
    for k in range(n):
        y=start+(high-start+t+s["fit"])*(k+1)/(n+1)-t-s["fit"]
        box("Shelf",t+.0625 if adjust else t-j,y,setback,span-.125 if adjust else span+2*j,t,
            length-setback-(.25 if adjust else 0),"#e3c89e")
    if s["frame"]:
        for x in (0,w-s["stile"]): box("Stile",x,toe,-t,s["stile"],h-toe,t,"#b48252")
        for y in (toe,h-s["rail"]): box("Rail",s["stile"],y,-t,w-2*s["stile"],s["rail"],t,"#b48252")
    if "door_spec" in job:
        spec=job["door_spec"]
        a,v,y=spec["width"],spec["height"],spec["y"]
        z=-t*(int(s["frame"])+int(s["doors"]=="overlay"))
        for x in (spec["x"],spec["x"]+a+s["reveal"]):
            if spec["style"]=="slab":
                box("Door",x,y,z,a,v,t,"#709a96")
                continue
            m,n=spec["stile"],spec["rail"]
            for X in (x,x+a-m): box("Door stile",X,y,z,m,v,t,"#709a96")
            for Y in (y,y+v-n): box("Door rail",x+m,Y,z,a-2*m,n,t,"#709a96")
            u=spec["tongue"]
            box("Door panel",x+m,y+n,z+(t-u)/2,a-2*m,v-2*n,u,"#537f7c")
            if spec["field"]:
                fw,fh=spec["field"]
                box("Door field",x+(a-fw)/2,y+(v-fh)/2,z,fw,fh,(t-u)/2,"#709a96")
    elif "doors" in job:
        p=json.loads((Path(job["doors"]["directory"])/"plan.json").read_text())[3][0][0][1]
        a,v=p[2][0]-p[0][0],p[2][1]-p[0][1]
        left=(w-2*a-s["reveal"])/2
        for x in (left,w-left-a):
            y=toe+s["reveal"]
            if s["doors"]=="inset": y+=s["rail"] if s["frame"] else (t+.25 if base else 2*t)
            box("Door",x,y,-t*int(s["frame"])-t*int(s["doors"]=="overlay"),a,v,t,"#709a96")
    for row in job.get("drawers",[]):
        g,q,u=s["reveal"],s["box_thickness"],s["slide_length"]
        a,y,v=row["width"],row["bottom"],row["wall"]
        x=(w-a)/2
        box("Drawer front",g,row["y"],-t,w-2*g,row["height"],t,"#588984")
        box("Floor",x,y,0,a,q,u)
        for X in (x,x+a-q): box("Box side",X,y+q,0,q,v,u)
        for Z in (0,u-q): box("Box end",x+q,y+q,Z,a-2*q,v,q)
    if job["kind"]=="corner":
        a=s["blind_width"]
        box("Blind cover",0 if s["blind_side"]=="left" else w-a,toe,-t,a,h-toe,t,"#789791")
    for side in ("left","right"):
        end=s.get("finished_ends") in (side,"both")
        if end: box("Finished end",-t if side=="left" else w,toe,0,t,h-toe,d)
        a=s.get("filler_"+side,0)
        if a: box("Filler",-a-end*t if side=="left" else w+end*t,toe,-t if s["frame"] else 0,a,h-toe,t)
    if s.get("decorative_toe"): box("Toe skin",t,0,s["toe_depth"]-t,span,toe,t,"#886043")
    return parts

def render(path,placements):
    data=[]
    steps=[]
    for i,(job,x,y,z,angle) in enumerate(placements,1):
        data.append([x,y,z,angle,boards(job)])
        s=job["settings"]
        notes=Path(job["case"]["directory"],"assembly.txt").read_text()
        notes+=" "+" ".join(job.get("shop_notes",[]))
        steps.append(f'<h3>C{i} &middot; {job["kind"].title()} &middot; {s["width"]} x {s["height"]} x {s["depth"]} in</h3><p>{escape(notes)}</p>')
    page="""<!doctype html><meta charset=utf-8><title>CarveLink | Assembly</title>
<style>body{margin:3% auto;width:92%;max-width:1180px;background:#f6f4ee;color:#193945;font:16px/1.6 Segoe UI,sans-serif}
header{border-bottom:3px solid #207468;display:flex;align-items:center;justify-content:space-between}h1{font-weight:600}small{letter-spacing:3px}
canvas{width:100%;height:57vh;background:#fff;touch-action:none;cursor:grab}label,button{margin-right:18px}button{background:#175d59;color:white;border:none;padding:10px 18px;border-radius:5px}
nav{padding:16px 0}article{background:white;padding:12px 28px;margin-top:16px}h3{color:#17655f}
@media print{nav{display:none}canvas{height:400px}article{break-inside:avoid}}</style>
<header><h1>Assembly guide</h1><small>CARVELINK / SHOP</small></header>
<nav><button onclick="yaw=-.6;pitch=.34;draw()">Isometric</button><button onclick="yaw=pitch=0;draw()">Front</button>
<label>Explode <input id=amount type=range min=0 max=100 value=0 oninput="draw()"></label>
<label><input id=hide type=checkbox onchange="draw()"> Hide fronts</label>Drag to rotate</nav>
<canvas id=view width=1800 height=1050></canvas>
<p>Assembly illustration in inches. Adjustable shelves are illustrative. Joinery, bores and hardware are detailed separately in the cutting files.</p>
<article><h2>Assembly sequence</h2><ol><li>Identify parts by cabinet and label. Match left and right sides with inside faces inward.</li>
<li>Test the joints on scrap. Dry-fit the bottom, fixed shelves and top or stretchers, then check diagonals.</li>
<li>Fit the kick where applicable. Square the case and attach the back. Fit frame rails between stiles.</li>
<li>Verify mounting and hardware against the actual installation. Fit shelf pins, shelves, hinges and doors as applicable. Check clearances.</li></ol>STEPS</article>
<script>
const jobs=DATA,ctx=view.getContext('2d'),C=Math.cos,S=Math.sin;
let yaw=-.6,pitch=.34;
function draw(){
 let faces=[],points=[];
 for(const [ox,oy,oz,angle,all] of jobs){
 let W=Math.max(...all.map(b=>b[1]+b[4])),H=Math.max(...all.map(b=>b[2]+b[5])),D=Math.max(...all.map(b=>b[3]+b[6])),a=angle*Math.PI/180;
 for(let [name,x,y,z,w,h,d,color] of all){
 if(hide.checked&&(name.startsWith('Door')||name==='Drawer front'))continue;
 let v=amount.value*.009;
 x+=(x+w/2-W/2)*v;y+=(y+h/2-H/2)*v;z+=(z+d/2-D/2)*v;
 let p=[];
 for(let i=0;i<8;i++){
 let X=x+(i&1?w:0),Y=y+(i&2?h:0)+oy,Z=z+(i&4?d:0);
 let A=ox+X*C(a)-Z*S(a),B=oz+X*S(a)+Z*C(a),R=A*S(yaw)+B*C(yaw);
 let q=[A*C(yaw)-B*S(yaw),-Y*C(pitch)-R*S(pitch),R*C(pitch)-Y*S(pitch)];
 p.push(q);points.push(q)}
 for(let f of [[0,1,3,2],[4,6,7,5],[0,2,6,4],[1,5,7,3],[0,4,5,1],[2,3,7,6]]){
 let pts=f.map(i=>p[i]),[u,b,c]=pts;
 if((b[0]-u[0])*(c[1]-u[1])-(b[1]-u[1])*(c[0]-u[0])>0)continue;
 faces.push([pts,color,f.includes(0)&&f.includes(1)?0:.14])}
 }}
 const width=view.width,height=view.height;
 let l=Infinity,r=-Infinity,b=Infinity,t=-Infinity;
 for(const [x,y] of points){l=Math.min(l,x);r=Math.max(r,x);b=Math.min(b,y);t=Math.max(t,y)}
 const k=.9*Math.min(width/(r-l),height/(t-b));
 const pixels=ctx.createImageData(width,height),depth=new Float32Array(width*height);
 depth.fill(Infinity);
 // Interpolate camera depth across each visible quad, including its edges.
 for(const [face,color,shade] of faces){
   const p=face.map(([x,y,z])=>[width/2+(x-(l+r)/2)*k,height/2+(y-(t+b)/2)*k,z]);
   const rgb=[1,3,5].map((j,i)=>parseInt(color.slice(j,j+2),16)*(1-shade)+[26,44,46][i]*shade);
   const ys=p.map(q=>q[1]),lo=Math.min(...ys),hi=Math.max(...ys);
   for(let y=Math.ceil(lo);y<hi;y++){
     const hits=[];
     for(let j=0;j<4;j++){
       const u=p[j],v=p[(j+1)%4];
       if((u[1]<=y)===(v[1]<=y))continue;
       const f=(y-u[1])/(v[1]-u[1]);
       hits.push([u[0]+(v[0]-u[0])*f,u[2]+(v[2]-u[2])*f]);
     }
     if(hits.length!==2)continue;
     const [a,b]=hits.sort((u,v)=>u[0]-v[0]);
     for(let x=Math.ceil(a[0]);x<b[0];x++){
       const i=y*width+x,z=a[1]+(b[1]-a[1])*(x-a[0])/(b[0]-a[0]);
       if(z>=depth[i])continue;
       depth[i]=z;
       const edge=Math.min(x-a[0],b[0]-x,y-lo,hi-y)<1.35;
       const fill=edge?[70,61,53]:rgb;
       for(let j=0;j<3;j++)pixels.data[i*4+j]=fill[j];
       pixels.data[i*4+3]=255;
     }
   }
 }
 ctx.putImageData(pixels,0,0);
}
function resize(){
 const ratio=Math.min(2,window.devicePixelRatio||1);
 view.width=Math.max(1,Math.round(view.clientWidth*ratio));
 view.height=Math.max(1,Math.round(view.clientHeight*ratio));
 draw();
}
window.addEventListener('resize',resize);
view.onpointerdown=e=>view.setPointerCapture(e.pointerId);
view.onpointermove=e=>{if(view.hasPointerCapture(e.pointerId)){yaw+=e.movementX*.009;pitch=Math.max(-1.5,Math.min(1.5,pitch-e.movementY*.009));draw()}};
resize()</script>"""
    path.write_text(page.replace("DATA",json.dumps(data)).replace("STEPS","".join(steps)),encoding="utf8")
