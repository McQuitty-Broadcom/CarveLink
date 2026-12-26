"""Frameless cabinet cutting schedules. All inputs are inches."""
from design import Part, case, positive

def doors(w,h,d,t,shelves,reveal):
    positive(reveal, t-reveal, w-3*reveal, h-2*reveal)
    parts=case(w,h,d,t,shelves)
    leaf=(w-3*reveal)/2
    parts.append(Part("Door",leaf,h-2*reveal,2))
    space=(h-2*t-shelves*t)/(shelves+1)
    return parts, f"""Two full-overlay slab doors. Case {w} x {h} x {d}, finished depth {d+t} before pulls.
Use butt joints. Fit top and bottom between full sides. Set {shelves} fixed shelves with {space:.4f} clear between boards.
Equalize diagonals and attach full back to rear edges. Hang doors with {reveal} perimeter and center gaps.
Check hinge overlay {t-reveal}, shelf interference and bore pattern against actual hardware before drilling."""

def drawers(w,h,d,t,fronts,box_t,slide,clearance,reveal):
    n=len(fronts)
    if not 1<=n<=12: raise ValueError("Supply 1 to 12 front heights from the top down")
    positive(t,box_t,slide,clearance,reveal,t-reveal,slide-2*box_t)
    if d-t < slide+.25: raise ValueError("Allow at least 1/4 inch behind the slides")
    if abs(sum(fronts)+(n+1)*reveal-h)>1e-6:
        raise ValueError("Front heights plus all reveals must equal case height")
    body=case(w,h,d,t,0)
    box_w=w-2*t-2*clearance
    end=box_w-2*box_t
    positive(end)
    boxes=[]
    notes=[f"Case {w} x {h} x {d}. Depth with fronts {d+t} before pulls.",
           "Fit top and bottom between full sides. Square the case and attach the back over the rear edges.",
           f"Use {n} pairs of {slide} side slides with {clearance} clearance each side. Verify actual hardware.",
           "Box ends fit between sides. Attach one full bottom underneath each box.",
           f"Keep closed boxes flush with the front of the case. Leave {reveal} between faces and at edges.",
           "Box elevations below are measured up from the upper face of the bottom case panel."]
    y=h-reveal
    for i,face in enumerate(fronts,1):
        y-=face
        # Reserve the panel overlap at each end and clearance for slide adjustment.
        low=max(y,t)+.5
        high=min(y+face,h-t)-.5
        wall=high-low-box_t
        if wall<2: raise ValueError(f"Drawer {i} needs a taller face")
        body.append(Part(f"Front{i}",w-2*reveal,face))
        boxes.extend([Part(f"Side{i}",slide,wall,2),Part(f"End{i}",end,wall,2),Part(f"Floor{i}",box_w,slide)])
        notes.append(f"Drawer {i}: face {face}, outside box {box_w} x {slide} x {wall+box_t}, box underside {low-t}.")
        y-=reveal
    return body,boxes,"\n".join(notes)
