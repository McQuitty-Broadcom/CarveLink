# CarveLink artwork guide

## Make a pear cutting board

Ask CarveLink to “Design an 11 × 16 inch pear cutting board on ¾ inch stock. Leave a half-inch rim around a ⅜ inch juice groove. Show me the drawing before I set up machining.”

Use **design_cutting_board** with these arguments, or pass an empty object for the same defaults.

~~~json
{
  "width": 11, "height": 16, "thickness": 0.75,
  "margin_x": 0.5, "margin_y": 1,
  "hole_diameter": 0.625,
  "groove_inset": 0.5, "groove_width": 0.375, "groove_depth": 0.125
}
~~~

<img src="pear-example.svg" width="260" alt="Smooth pear with the groove crossing the shoulders below the hanger">

1. Open the returned SVG to inspect the shape. In VCarve create a single-sided **12 × 18 × 0.75 inch** job with a lower-left datum. The margins are per side.
2. Use **File → Import → Import Vectors** and select `design.svg`. Choose the DXF instead if named layers are more important than curve handles. Import only one file to avoid duplicate vectors.
3. Select all four vectors. Check for **11 × 16 inches** or **279.4 × 406.4 mm**. Verify the profile has 0.5 inch clearance on both sides and 1 inch at top and bottom. Check the hanger diameter independently.
4. The outer groove wall is 10 inches wide and the inner is 9.25 inches wide. The two loops close below the handle. Groove inset measures from the main body edge to the outside wall. Groove depth appears in `review.json`. The files contain geometry only.
5. Review closed contours, material thickness, tool fit and all machining settings in VCarve. Neither the color fill nor the two groove lines define a toolpath. No feed, bit, depth or machine code is applied.

Set `hole_diameter` or `groove_width` to zero to omit that feature. A tight bend may cause the inner offset to fold. Reduce the inset or width or enlarge the board if rejected. Geometry checks do not model a physical cutter or guarantee a minimum structural wall thickness.

### Revise without overwriting

All output lives in `Documents/CarveLink Projects/Artwork/<drawing_id>`. Save the ID returned with the drawing. Call **drawing_recipe** with that ID to read the parameters. To narrow the groove, call **edit_vectors** with the following arguments, substituting your ID.

~~~json
{"drawing_id":"0123456789abcdef","changes":{"groove_width":0.25,"groove_depth":0.1}}
~~~

A revision has a new ID, its own SVG, DXF, recipe and review, and a link to the parent. A saved CRV stays unchanged. To bring back edits from VCarve, export a full-size SVG or a planar DXF with units into the Inbox. Call **import_artwork** with `parent_drawing_id` to link the geometry to the prior drawing. This creates a snapshot of the exported paths. Original board parameters, text strings, joins, depths and toolpaths cannot be recovered from those paths.

## Design vectors

Coordinates are inches from the lower-left corner. An SVG path string in a **design_vectors** request uses that same positive-up coordinate system. Imported SVG files use normal SVG positive-down coordinates.

~~~json
{
  "width": 18, "height": 12, "thickness": 0.75,
  "shapes": [
    {"id":"Tray","kind":"rect","x":1,"y":1,"width":16,"height":10,"radius":1.25}
  ],
  "operations": [
    {"op":"offset","target":"Tray","result":"Recess","distance":-0.625}
  ]
}
~~~

<img src="tray-example.svg" width="360" alt="Two rounded tray contours">

Every shape has a unique ID beginning with a letter. Use up to 40 letters, digits, hyphens or underscores. DXF reserves Defpoints in any capitalization for both shape and edit result IDs. Each shape has a kind and the fields below.

| Kind | Fields and meaning |
| --- | --- |
| rect | x, y, width, height, optional corner radius |
| circle | x, y center and radius |
| arc | x, y center, radius, start and signed sweep in degrees, positive counterclockwise from the right |
| polygon, polyline | points as ordered [x,y] pairs. Polygon closes automatically |
| spline | points as 4–256 cubic B-spline control points |
| path | d with SVG M, L, H, V, Q, T, C, S, A, Z commands, including relative forms |
| text | text, x and y at the baseline, height of a capital H, optional spacing in inches, and font of sans, serif or mono. Uses locally installed Arial, Times New Roman or Courier New. Basic left-to-right glyph outlines without complex shaping |

Run operations in order. Each needs `op` and `target`. A fresh `result` ID preserves the inputs. Without it the result replaces the target and a boolean consumes the other input. Rotation, mirroring and uniform scale use the bounding-box center.

| Operation | Extra fields |
| --- | --- |
| move | dx, dy |
| rotate | degrees |
| mirror | axis x for reflection across a horizontal line, y for vertical |
| scale | positive factor |
| align | anchor left, right, top, bottom, center, center_x or center_y. Optional other ID controls the reference, otherwise uses the stock |
| fillet | radius on a closed straight polygon |
| offset | signed distance on one closed loop. Positive expands, negative shrinks |
| union, subtract, intersection | other ID. Subtract removes other from target. Compound paths use even-odd fill |

To edit a specific shape, pass `changes` as an empty object and `shape_changes` as `{"Tray":{"width":15}}`. To change the edit sequence, replace the entire operations array in changes. Boolean and offset results are straight segments. Cubic approximations represent arcs. DXF uses named polyline layers and a native circle for the pear hanger. Curve flattening targets 0.00025 inch per subdivision. Verify dimensional tolerances independently.

## Import artwork

Put a file directly under `Documents/CarveLink Projects/Inbox`. Call **import_artwork** with `{"filename":"leaf.svg","width":12,"height":18,"thickness":0.75}`. Shapes are numbered Vector1, Vector2 and so on in source order. Review open_contours before using a closed operation.

- SVG accepts paths, lines, circles, ellipses, rectangles, polylines, polygons and transformed groups. Use explicit physical dimensions. Pixels use 96 per inch. A viewBox alone maps to the supplied stock with centered aspect preservation. A smaller physical SVG is placed from the upper left. Expand text, styles, hidden objects, references and clipping before import. Only the geometric path is read, including for wide strokes.
- DXF accepts model-space XY lines, arcs, circles, ellipses, 2D polylines including bulges, and supported control-point splines. Declare inches or millimeters. Explode blocks and convert text to outlines first.
- Up to 2 MB per input, 500 imported contours, 30,000 curve segments, 100 edits and 150,000 flattened vertices. Simplify large files first. Check alignment, scale and closure in VCarve. Use trusted local files.
- Artwork IDs belong to a separate design workflow. The V4 gadget still accepts validated cabinet and polygon projects. Use **sync_project** only for full-stock exports of straight closed outside profiles with the original ordering and declared DXF inch units.

## Example library

[Download the recipe data](artwork-examples.json). Use the pear entry with **design_cutting_board** and any other entry with **design_vectors**. The names below link to the generated SVGs.

| Example | Expected geometry |
| --- | --- |
| [Pear](pear-example.svg) | Profile, hanger and two groove boundaries |
| [Charcuterie board](charcuterie-example.svg) | Curved handle and hanger |
| [Serving tray](tray-example.svg) | Rounded rim and inset recess |
| [Orchard sign](sign-example.svg) | Centered outlined letters and border |
| [Wood box](box-example.svg) | Six butt-joint panel blanks for ¾ inch stock, loose lid |
| [Adirondack back](adirondack-example.svg) | Five crown-topped back slats, a layout exercise only |
| [Kitchen](EXAMPLES.md#kitchen-plan) | Cabinet assembly, placement and sheet planning |

<img src="charcuterie-example.svg" width="140" alt="Charcuterie board"> <img src="sign-example.svg" width="320" alt="Orchard sign"> <img src="box-example.svg" width="260" alt="Box panels"> <img src="adirondack-example.svg" width="160" alt="Five back slat profiles">

The source package includes `samples.py` to regenerate the six art examples on Windows.
