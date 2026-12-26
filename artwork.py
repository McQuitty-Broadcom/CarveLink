"""Revision-based artwork projects. No machine operations are inferred."""
import json
import re
import shutil
import uuid
import ezdxf
import ezdxf.path as ep

import checks
import exchange
import pear
from curves import bounded, edit, fields, flat, name, num, require, shape
from exchange import fmt, serialize

LIMIT = 4_000_000
BOARD = dict(width=11, height=16, thickness=.75, margin_x=.5, margin_y=1,
             hole_diameter=.625, groove_inset=.5, groove_width=.375, groove_depth=.125)


def budget(groups):
    require(sum(len(g) for g in groups.values()) <= 1000 and
            sum(len(p) for g in groups.values() for p in g) <= 30000, "Simplify drawing")
    for paths in groups.values():
        for p in paths:
            bounded(p)


def render(recipe):
    num(recipe["thickness"],.001,100)
    if "shapes" not in recipe:
        require(recipe.keys()==BOARD.keys(), "Unknown pear parameter")
        return pear.board(**recipe)
    fields(recipe, "shapes operations width height thickness")
    w,h = num(recipe["width"],.01,1000),num(recipe["height"],.01,1000)
    require(1 <= len(recipe["shapes"]) <= 500 and len(recipe["operations"]) <= 100, "Use 1-500 shapes and up to 100 edits")
    groups = {}
    segments = 0
    for data in recipe["shapes"]:
        key = name(data["id"])
        require(key.casefold() not in {k.casefold() for k in groups}, "Duplicate shape ID")
        groups[key] = shape(data)
        segments += sum(len(p) for p in groups[key])
        require(segments<=30000,"Simplify drawing")
        require(groups[key], "Empty shape")
    budget(groups)
    for op in recipe["operations"]:
        edit(groups,op,w,h)
        budget(groups)
    require(len({k.casefold() for k in groups})==len(groups), "Duplicate layer name")
    return groups,w,h


def output(folder, recipe, groups, w, h):
    is_board = "shapes" not in recipe
    doc = ezdxf.new("R2010", units=1)
    model = doc.modelspace()
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{fmt(w)}in" height="{fmt(h)}in" viewBox="0 0 {fmt(w)} {fmt(h)}">']
    colors = dict(Profile="#ce9050",Hanger="#ffffff",GrooveOuter="#774523",GrooveInner="#e1ac6c")
    count = opened = vertices = 0
    layers = {}
    for key,paths in groups.items():
        doc.layers.add(key)
        box = ep.bbox(paths)
        require(box.extmin.x >= -1e-7 and box.extmin.y >= -1e-7 and box.extmax.x <= w+1e-7
                and box.extmax.y <= h+1e-7, f"{key} exceeds the stock")
        layers[key] = dict(contours=len(paths),bounds=[round(n,7) for n in (*box.extmin.vec2,*box.extmax.vec2)])
        for i,p in enumerate(paths):
            pts = flat(p)
            vertices += len(pts)
            require(vertices<=150000, "Too many flattened vertices")
            if p.is_closed:
                checks.ring([(max(0,min(x,w)),max(0,min(y,h))) for x,y in pts],w,h)
            else:
                opened += 1
            count += 1
            fill = colors[key] if is_board else "none"
            attr = f'fill="{fill}" stroke="#482e21" stroke-width="0.012"' if is_board else 'fill="none" stroke="#15465b" stroke-width="0.015"'
            if is_board and key=="Hanger":
                x,y = box.center.vec2
                r = recipe["hole_diameter"]/2
                lines.append(f'<circle id="{key}" cx="{fmt(x)}" cy="{fmt(h-y)}" r="{fmt(r)}" {attr}/>')
                model.add_circle((x,y),r,dxfattribs={"layer":key})
            else:
                lines.append(f'<path id="{key}-{i+1}" d="{serialize(p,h)}" {attr}/>')
                model.add_lwpolyline(pts, close=p.is_closed, dxfattribs={"layer":key})
    lines.append("</svg>")
    (folder/"design.svg").write_text("\n".join(lines),encoding="utf8")
    doc.saveas(folder/"design.dxf")
    return dict(contours=count,open_contours=opened,layers=layers)


def save(projects,recipe,parent=None):
    data = json.dumps(recipe,allow_nan=False,indent=2).encode()
    require(len(data)<=LIMIT,"Simplify recipe")
    try:
        groups,w,h = render(recipe)
    except (IndexError,KeyError,TypeError,ArithmeticError) as exc:
        raise ValueError(f"Check drawing fields and geometry ({exc})") from exc
    root = projects/"Artwork"
    root.mkdir(parents=True,exist_ok=True)
    ident = uuid.uuid4().hex[:16]
    final = root/ident
    # Create alongside the final folder. Windows private temp ACLs can prevent
    # VCarve's separate file picker from reading a renamed temporary directory.
    stage = root/(".building-"+ident)
    stage.mkdir()
    try:
        report = output(stage,recipe,groups,w,h)
        result = dict(drawing_id=ident,parent=parent,stock_inches=[w,h,recipe["thickness"]],
                      svg=str(final/"design.svg"),dxf=str(final/"design.dxf"),recipe=str(final/"recipe.json"),
                      instructions="Open SVG in VCarve for curves or import DXF for layered polylines. Verify dimensions and assign toolpaths manually.",**report)
        if "shapes" not in recipe and recipe["groove_width"]:
            result["groove"] = {k:recipe[k] for k in ("groove_width","groove_inset","groove_depth")}
        (stage/"recipe.json").write_bytes(data)
        (stage/"review.json").write_text(json.dumps(result,indent=2),encoding="utf8")
        stage.rename(final)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    return result


def load(projects,drawing_id):
    require(re.fullmatch("[0-9a-f]{16}",drawing_id),"Invalid drawing ID")
    folder = (projects/"Artwork").resolve()
    file = (folder/drawing_id/"recipe.json").resolve()
    require(file.parent==folder/drawing_id and file.is_file() and file.stat().st_size<=LIMIT,"Unknown or invalid drawing")
    recipe = json.loads(file.read_bytes())
    require(isinstance(recipe,dict),"Damaged drawing recipe")
    return recipe


def register(c):
    @c.app.tool()
    def design_vectors(width:float,height:float,shapes:list[dict],thickness:float=.75,operations:list[dict]|None=None)->dict:
        """Create editable inch artwork with lower-left origin. Shapes need id and kind (path with SVG d, polygon/polyline/spline with points, rect, arc, circle, text). Ordered edits need op and target. Exports SVG and DXF only."""
        return save(c.projects, dict(width=width,height=height,thickness=thickness,shapes=shapes,operations=operations or []))

    @c.app.tool()
    def design_cutting_board(width:float=11,height:float=16,thickness:float=.75,margin_x:float=.5,margin_y:float=1,
                             hole_diameter:float=.625,groove_width:float=.375,groove_inset:float=.5,groove_depth:float=.125)->dict:
        """Design a pear cutting board in inches. Set groove_width or hole_diameter to zero to omit. Depth is a design note. Open SVG in VCarve, no toolpaths."""
        return save(c.projects,dict(width=width,height=height,thickness=thickness,margin_x=margin_x,margin_y=margin_y,
                                    hole_diameter=hole_diameter,groove_width=groove_width,groove_depth=groove_depth,groove_inset=groove_inset))

    @c.app.tool()
    def import_artwork(filename:str,width:float,height:float,thickness:float=.75,parent_drawing_id:str|None=None)->dict:
        """Import visible SVG geometry or planar inch/mm DXF from Inbox. Give stock in inches. Optionally link a new export to an earlier drawing. Snapshots geometry only."""
        if parent_drawing_id is not None:
            load(c.projects,parent_drawing_id)
        shapes = exchange.read(c.projects,filename,num(width,.01,1000),num(height,.01,1000))
        return save(c.projects,dict(width=width,height=height,thickness=thickness,shapes=shapes,operations=[]),parent_drawing_id)

    @c.app.tool()
    def edit_vectors(drawing_id:str,changes:dict,shape_changes:dict|None=None)->dict:
        """Make a new revision. Replace recipe fields in changes (including operations) or patch individual shapes by ID with shape_changes. Use pear parameters for boards."""
        recipe = load(c.projects,drawing_id)
        require(changes or shape_changes,"Supply at least one change")
        require(changes.keys() <= recipe.keys(), "Unknown drawing parameter")
        recipe.update(changes)
        for key,patch in (shape_changes or {}).items():
            matches = [s for s in recipe.get("shapes",[]) if s["id"]==key]
            require(len(matches)==1 and isinstance(patch,dict) and "id" not in patch,"Invalid shape edit")
            matches[0].update(patch)
        return save(c.projects,recipe,drawing_id)

    @c.app.tool()
    def drawing_recipe(drawing_id:str)->dict:
        """Read editable board parameters or artwork source and operations by drawing ID."""
        return load(c.projects,drawing_id)
