"""Reproducible, geometry-only projects for the artwork guide."""
from pathlib import Path
import json
import tempfile
import artwork


def rect(key,x,y,width,height,radius=0):
    return dict(id=key,kind="rect",x=x,y=y,width=width,height=height,radius=radius)


def vectors(w,h,shapes,*edits):
    return dict(width=w,height=h,thickness=.75,shapes=shapes,operations=list(edits))


SAMPLES = {
    "pear": artwork.BOARD,
    "charcuterie": vectors(10,20,[
        dict(id="Board",kind="path",d="M2 1 H8 Q9 1 9 2 V12 C9 15 6 13 6 16 V18 A1 1 0 0 1 4 18 V16 C4 13 1 15 1 12 V2 Q1 1 2 1 Z"),
        dict(id="Hanger",kind="circle",x=5,y=18,radius=.32)]),
    "tray": vectors(18,12,[rect("Tray",1,1,16,10,1.25)],
        dict(op="offset",target="Tray",result="Recess",distance=-.625)),
    "sign": vectors(18,7,[rect("Sign",.5,.5,17,6,.6),
        dict(id="Letters",kind="text",text="ORCHARD",height=1.65,font="serif",spacing=.1,x=1,y=2)],
        dict(op="align",target="Letters",anchor="center",other="Sign"),
        dict(op="offset",target="Sign",result="Border",distance=-.25)),
    "box": vectors(24,18,[rect("Bottom",1,1,10,6),rect("Lid",12,1,10,6),
        rect("Front",1,8,10,4),rect("Back",12,8,10,4),
        rect("Left",1,13,4.5,4),rect("Right",7,13,4.5,4)]),
    "adirondack": vectors(22,34,[
        dict(id=f"Slat{i+1}",kind="path",
             d=f"M{x} 1 h3.5 V{top} q-1.75 1.5 -3.5 0 Z")
        for i,(x,top) in enumerate(zip([1,5,9,13,17],[28,30,31,30,28]))])
}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        for key,recipe in SAMPLES.items():
            result=artwork.save(Path(tmp),recipe)
            Path(key+"-example.svg").write_bytes(Path(result["svg"]).read_bytes())
            print(key,result["contours"])
    Path("artwork-examples.json").write_text(json.dumps(SAMPLES,indent=2),encoding="utf8")
