import math
from pathlib import Path
import ezdxf
import pytest
import carvelink as c
import curves
import exchange
from test_bridge import host, call


def rectangle(key="Base",**kw):
    return dict(dict(id=key,kind="rect",x=1,y=1,width=5,height=3),**kw)


def design(shapes,ops=None):
    return call("design_vectors",width=12,height=18,shapes=shapes,operations=ops)


def test_arc_precision():
    p=curves.path_data("M100 50 A50 50 0 0 1 50 100")[0]
    assert len(p)>=4
    assert all(abs(math.hypot(x-50,y-50)-50)<.0001 for x,y in curves.flat(p))
    assert tuple(p.end.vec2)==(50,100)
    assert len(curves.path_data("M0 0 A0 1 0 0 1 1 1")[0])==1


def test_samples(host):
    import samples
    for key,recipe in samples.SAMPLES.items():
        if key=="sign" and not Path("C:/Windows/Fonts/times.ttf").exists():
            pytest.skip("Windows font unavailable")
        result=call("design_cutting_board" if key=="pear" else "design_vectors",**recipe)
        assert result["open_contours"]==0
        assert Path(result["svg"]).is_file()


def test_failed_output_cleanup(host,monkeypatch):
    import artwork
    def fail(*args):
        raise OSError("No space")
    monkeypatch.setattr(artwork,"output",fail)
    with pytest.raises(OSError):
        design([rectangle()])
    assert not list((c.projects/"Artwork").iterdir())


def test_pear(host):
    board=call("design_cutting_board")
    assert board["stock_inches"] == [12,18,.75]
    assert board["contours"]==4 and board["open_contours"]==0
    assert board["layers"]["Profile"]["bounds"]==[.5,1,11.5,17]
    assert board["layers"]["GrooveOuter"]["bounds"][:3]==[1,1.5,11]
    assert board["layers"]["GrooveInner"]["bounds"][:3]==[1.375,1.875,10.625]
    assert Path(board["svg"]).read_text().count("C")>100
    before=Path(board["recipe"]).read_bytes()
    new=call("edit_vectors",drawing_id=board["drawing_id"],changes=dict(groove_width=.25,hole_diameter=0))
    assert new["parent"]==board["drawing_id"] and new["contours"]==3
    assert call("drawing_recipe",drawing_id=new["drawing_id"])["groove_width"]==.25
    assert Path(board["recipe"]).read_bytes()==before
    assert call("design_cutting_board",groove_width=0)["contours"]==2


@pytest.mark.parametrize("kw",[dict(groove_depth=.75),dict(groove_width=-1),dict(hole_diameter=2),
                                dict(groove_inset=4),dict(width=math.nan),dict(thickness=0)])
def test_invalid_board(host,kw):
    with pytest.raises(ValueError):
        call("design_cutting_board",**kw)


@pytest.mark.parametrize("ext",["svg","dxf"])
def test_round_trip(host,ext):
    b=call("design_cutting_board")
    f=c.projects/"Inbox"/("Pear."+ext)
    f.parent.mkdir(parents=True)
    f.write_bytes(Path(b[ext]).read_bytes())
    result=call("import_artwork",filename=f.name,width=12,height=18,parent_drawing_id=b["drawing_id"])
    assert result["parent"]==b["drawing_id"]
    assert result["contours"]==4 and result["open_contours"]==0
    for original,loaded in zip(b["layers"].values(),result["layers"].values()):
        assert original["bounds"]==pytest.approx(loaded["bounds"],abs=.0003)
    f.unlink()
    assert call("edit_vectors",drawing_id=result["drawing_id"],changes={"height":20})["contours"]==4


def test_shapes(host):
    shapes=[dict(kind="spline",points=[[1,2],[2,3],[3,1],[4,2],[6,1]],id="Wave"),
            dict(kind="path",id="Flourish",d="M1 3c1 1 2 1 3 0s1 0 2 0q1 1 1 0a1 1 0 0 1 2 0"),
            dict(kind="arc",id="Bow",x=6,y=6,radius=2,start=0,sweep=180),
            dict(kind="circle",id="Dot",x=8,y=8,radius=1)]
    result=design(shapes)
    assert result["open_contours"]==3
    assert result["layers"]["Bow"]["bounds"]==[4,6,8,8]
    assert "Q" in Path(result["svg"]).read_text()
    changed=call("edit_vectors",drawing_id=result["drawing_id"],changes={},shape_changes={"Dot":{"radius":2}})
    assert changed["layers"]["Dot"]["bounds"]==[6,6,10,10]


def test_operations(host):
    edits=[dict(op="fillet",target="Base",radius=.25),
           dict(op="offset",target="Base",distance=.125,result="Rim"),
           dict(op="offset",target="Base",distance=-.125,result="Inset"),
           dict(op="mirror",target="Base",axis="y"),dict(op="scale",target="Base",factor=.5),
           dict(op="rotate",target="Base",degrees=90),dict(op="align",target="Base",anchor="center"),
           dict(op="move",target="Base",dx=1,dy=0)]
    layers=design([rectangle()],edits)["layers"]
    assert layers["Base"]["bounds"]==[6.25,7.75,7.75,10.25]
    assert layers["Rim"]["bounds"][0]==pytest.approx(.875,abs=.0003)
    assert layers["Inset"]["bounds"][0]==pytest.approx(1.125,abs=.0003)


@pytest.mark.parametrize("op,extent",[("union",[1,1,8,4]),("subtract",[1,1,3,4]),("intersection",[3,1,6,4])])
def test_boolean(host,op,extent):
    b=design([rectangle(),rectangle("Other",x=3)],[dict(op=op,target="Base",other="Other")])
    assert list(b["layers"])==["Base"]
    assert b["layers"]["Base"]["bounds"]==extent


@pytest.mark.parametrize("op",[dict(op="offset",distance=-2),dict(op="align",anchor="bad"),dict(op="scale",factor=0),
                               dict(op="fillet",radius=2),dict(op="subtract",other="Base"),dict(op="move",x=1)])
def test_reject_edits(host,op):
    with pytest.raises(ValueError):
        design([rectangle()],[dict(op,target="Base")])


@pytest.mark.parametrize("d",["M1 1 C3 -20 4 2 5 2","M1 1L4 4 1 4 4 1Z","M1 1 L","M1 1X5 3","M1 1L1 1"])
def test_reject_path(host,d):
    with pytest.raises(ValueError):
        design([dict(kind="path",id="Cut",d=d)])


def test_metric_import(host):
    f=c.projects/"Inbox"/"arc.dxf"
    f.parent.mkdir(parents=True)
    doc=ezdxf.new(units=4)
    m=doc.modelspace()
    m.add_arc((50.8,50.8),25.4,0,180)
    m.add_lwpolyline([(25.4,25.4,.25),(50.8,25.4,0)],format="xyb")
    doc.saveas(f)
    result=call("import_artwork",filename=f.name,width=6,height=6)
    assert result["layers"]["Vector1"]["bounds"]==[1,2,3,3]
    assert result["open_contours"]==2
    doc.units=0
    doc.saveas(f)
    with pytest.raises(ValueError):
        call("import_artwork",filename=f.name,width=6,height=6)


def test_svg_transform(host):
    f=c.projects/"Inbox"/"a.svg"
    f.parent.mkdir(parents=True)
    f.write_text('<svg width="254mm" height="254mm" viewBox="0 0 100 100"><g transform="translate(10 20) scale(2)"><rect width="30" height="10"/></g></svg>')
    b=call("import_artwork",filename=f.name,width=10,height=10)
    assert b["layers"]["Vector1"]["bounds"]==[1,6,7,8]


@pytest.mark.parametrize("item",['<script/>','<image href="local"/>','<g visibility="hidden"/>','<use/>','<rect style="display:none"/>'])
def test_reject_svg(host,item):
    with pytest.raises(ValueError):
        list(exchange.svg(('<svg viewBox="0 0 10 10">'+item+'</svg>').encode(),10,10))


def test_reject_names(host):
    with pytest.raises(ValueError):
        call("drawing_recipe",drawing_id="../outside")
    with pytest.raises(ValueError):
        call("import_artwork",filename="../art.svg",width=2,height=2)
    with pytest.raises(ValueError):
        design([rectangle('bad"'),rectangle()])
    with pytest.raises(ValueError):
        design([rectangle(),rectangle("base")])


@pytest.mark.parametrize("mode,left,right",[(" none ",0,4),("none",0,4),(" xMidYMid meet ",1,3)])
def test_svg_aspect_spacing(host,mode,left,right):
    f=c.projects/"Inbox"/"aspect.svg"
    f.parent.mkdir(parents=True)
    f.write_text(f'<svg width="4in" height="2in" viewBox="0 0 2 2" preserveAspectRatio="{mode}"><rect width="2" height="2"/></svg>')
    b=call("import_artwork",filename=f.name,width=4,height=2)
    assert b["layers"]["Vector1"]["bounds"]==[left,0,right,2]


def test_reserved_layer(host):
    with pytest.raises(ValueError,match="Defpoints"):
        design([rectangle("Defpoints")])
    with pytest.raises(ValueError,match="Defpoints"):
        design([rectangle()],[dict(op="move",target="Base",dx=1,dy=0,result="dEFPOINTS")])
