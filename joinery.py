"""Frameless carcasses. Face-up machining, applied or rear-rabbeted backs."""
from math import cos,sin,pi
from design import Part,nest,positive,save
from checks import bounds,defaults

def rect(x,y,w,h):
    positive(w,h)
    return [(x,y),(x+w,y),(x+w,y+h),(x,y+h)]

def circle(x,y,d):
    positive(d)
    return [(x+d*cos(i*pi/24)/2,y+d*sin(i*pi/24)/2) for i in range(48)]

def feature(page,meta,parent,op,depth,pts):
    page.append((op.replace("_","")+str(len(page)+1),pts))
    meta.append(dict(op=op,parent=parent,depth=depth))

def pins(page,meta,parent,x,y,w,h,count,inset_mm,depth_mm):
    if not 1<=count<=100: raise ValueError("Choose 1 to 100 holes per row")
    positive(inset_mm,depth_mm)
    inset=inset_mm/25.4
    if inset<=2.5/25.4 or w<=2*inset+5/25.4 or h<=(32*(count-1)+5)/25.4:
        raise ValueError("Shelf pin pattern does not fit")
    for u in (x+inset,x+w-inset):
        for k in range(count):
            v=y+h/2+(k-(count-1)/2)*32/25.4
            feature(page,meta,parent,"SHELF_PIN_5MM",depth_mm/25.4,circle(u,v,5/25.4))

def build(root,base,w,h,d,t,back,joint,fit,shelves,rows,pin_depth,toe,kick,rebate,
          sw,sh,cutter,gap,blind=0,setback=0,open_back=False):
    positive(w,h,d,t,back,joint,t-joint,sw,sh,cutter,gap)
    if not 0<=fit<t/2 or not 0<=rebate<t or not 0<=shelves<=30 or not 0<=rows<=100:
        raise ValueError("Check fit, rabbet depth, shelves and pin count")
    if cutter>t+fit or joint>=t or (rebate and cutter>back):
        raise ValueError("Check cutter and pocket dimensions")
    if base: positive(toe,kick)
    if rows and shelves>rows: raise ValueError("Insufficient shelf pin positions")
    width=w-2*t
    length=d-back
    if not 0<=blind<length-setback-cutter: raise ValueError("Check stopped dado length")
    side=d if rebate else length
    span=width+2*joint
    low=(toe+.25 if base else t)
    top=h-2*t-fit
    start=low+t+fit
    stop=h-t if base else top
    positive(width-.125,length-kick,length-.25,stop-start)
    if base: positive(length-8, toe-t, length-kick-t)
    slots=[low]
    if not base: slots.append(top)
    if not rows:
        clear=(stop-start-shelves*(t+fit))/(shelves+1)
        positive(clear)
        slots.extend(start+(k+1)*clear+k*(t+fit) for k in range(shelves))
    panels=[Part("Left",side,h),Part("Right",side,h),Part("Bottom",span,length)]
    if base:
        panels.extend([Part("Stretcher",width,4,2),Part("Kick",width,toe)])
    else: panels.append(Part("Top",span,length))
    if shelves:
        panels.append(Part("Adjustable" if rows else "Fixed",width-.125 if rows else span,(length-.25 if rows else length)-setback,shelves))
    pages=nest(panels,sw,sh,max(gap,2*cutter+.0625))
    ops=[]
    for page in pages:
        meta=defaults(page)
        ops.append(meta)
        for i,(name,p) in enumerate(list(page),1):
            x,y,r,u=bounds(p)
            if blind and name in ("Top","Bottom","Fixed"):
                page[i-1]=(name,[(x+joint,y),(r-joint,y),(r-joint,y+blind),(r,y+blind),
                                 (r,u),(x,u),(x,y+blind),(x+joint,y+blind)])
            if name not in ("Left","Right"): continue
            left=name=="Left"
            front=x if left else r-length
            if base:
                poly=[(kick,0),(side,0),(side,h),(0,h),(0,toe),(kick,toe)]
                page[i-1]=(name,[(x+a if left else r-a,y+b) for a,b in poly])
            for k,v in enumerate(slots):
                skip=blind+(setback if k>=(1 if base else 2) else 0)
                feature(page,meta,i,"DADO",joint,rect(front+skip if left else front,y+v,length-skip,t+fit))
            if rebate:
                feature(page,meta,i,"RABBET",rebate,rect(r-back if left else x,y,back,h))
            if rows:
                pins(page,meta,i,front,y+start,length,stop-start,rows,37,pin_depth)
    notes=(f"Outside {w} x {h} x {d} in. Machine inside faces up. Left front at minimum X, right front at maximum X. "
           f"Dado width {t+fit:.5f}, depth {joint}, lower edges {sorted(round(s,5) for s in slots)} above side bottom. "
           "Test fit actual stock. Square internal corners or ease mating edges after routing. ")
    if base:
        notes+=f"Toe recess {toe} high by {kick} deep. Mount kick behind recess and both stretchers flat at top. "
    if rows:
        notes+=f"{rows} positions per row on 32 mm pitch, 37 mm from front and rear of usable depth. Verify 5 mm pins and {pin_depth} mm blind depth. "
    if blind: notes+=f"Stopped dado front shoulder {blind} in. Ease mating corners. "
    if setback: notes+=f"Shelf setback {setback} in. "
    notes+="Square before attaching back flush at top. Supply structural mounting separately."
    if open_back:
        notes=notes.replace("Square before attaching back flush at top.", "Open back. Check bracing, stretchers, services and manufacturer clearances.")
        return {"case":save(root,pages,sw,sh,t,notes,ops,cutter)}
    backs=nest([Part("Back",width+2*rebate if rebate else w,h-toe)],sw,sh,max(gap,2*cutter+.0625))
    body=save(root,pages,sw,sh,t,notes,ops,cutter)
    rear=save(root,backs,sw,sh,back,notes,diameter=cutter)
    return {"case":body,"back":rear}
