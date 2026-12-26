# CarveLink 0.8.0 alpha

Local MCP server and Lua gadget for VCarve Pro 12.5 on Windows. Design cabinets and editable 2D artwork in inches, inspect numbered sheets and send one drawing at a time to VCarve. Independent project by Thomas McQuitty (@chipset), MIT licensed. Vectric software and tool databases are not distributed.

[Download 0.8.0 for Windows](https://github.com/McQuitty-Broadcom/CarveLink/releases/download/v0.8.0-alpha/CarveLink-0.8.0-Windows.zip) | [Checksums and release notes](https://github.com/McQuitty-Broadcom/CarveLink/releases/tag/v0.8.0-alpha) | [Worked examples](EXAMPLES.md) | [Changes](CHANGELOG.md) | [Safety and reporting](SECURITY.md)

### Example output

![Three views of the same base and upper cabinets, assembled, with the doors hidden to reveal the shelves, and with the parts separated](cabinet-views.png)

Try the [interactive assembly](kitchen-example.html) from the [kitchen example](EXAMPLES.md#kitchen-plan). Drag to rotate, check **Hide fronts** to see the shelves, or move **Explode** to separate the parts.

### Organic outlines

Use **design_cutting_board** to make a pear with a hanging hole and a two-wall juice groove. The example below is the actual SVG output. The [artwork guide](ARTWORK.md) includes six editable designs and the import rules.

<img src="pear-example.svg" width="210" alt="Pear cutting board with a hanging hole and two smooth groove walls"> <img src="charcuterie-example.svg" width="160" alt="Paddle board with round handle"> <img src="sign-example.svg" width="320" alt="ORCHARD in outlined serif letters">

**design_vectors** supports Béziers, splines, circles, arcs, lettering outlines and shape edits. **import_artwork** reads supported SVG and DXF curves. Read the parameters with **drawing_recipe** and create revisions with **edit_vectors**. Import the resulting SVG directly in VCarve to preserve smooth paths. Depth is a design note. These drawings have no automatic toolpaths.

For the straight-sided gadget workflow try the [leaf example](EXAMPLES.md#organic-outlines) on an 18 by 10 inch blank. It uses 128 short straight segments. Use draw or import_drawing for flattened contours. CarveLink does not sculpt 3D reliefs.

<img src="leaf-example.svg" width="320" alt="An asymmetric green leaf with a rounded base and tapered tip">

### Your first cabinet

After [setup](#install-or-upgrade), paste this into Codex or another connected MCP client. You can leave VCarve closed for the design and review.

> Use CarveLink to create a default upper_cabinet. Keep the case and back project IDs separate. Run validate_geometry on case sheet 1, generate its cut list and show the overview link. Stop before staging anything.

Expect **six case panels, four dados and 76 shelf-pin holes** on a single 48 × 96 × 0.75 in sheet. The 24 × 30 × 0.25 in back has its own project. Open the case overview to check the sheet layout. Use the operation schedule to see which holes and dados belong to each side.

![Upper cabinet sheet layout with two side panels, four dados in green, 76 shelf-pin holes in blue, a top, a bottom and two shelves](upper-layout.png)

The [sheet drawing](upper-example.svg) shows the occupied area. In the [operation schedule](upper-operations.csv), vectors 5 and 6 are the sides. Each side has two dados and two rows of 19 holes.

| What you want to do | Instructions | Example output |
| --- | --- | --- |
| Fit dados to measured plywood | [Build a base cabinet](EXAMPLES.md#base-cabinet) | [Grouped cut list](base-cutlist.csv) |
| Compare fixed and adjustable shelves | [Build an upper cabinet](EXAMPLES.md#upper-cabinet) | [Parts](upper-parts.csv) · [Operations](upper-operations.csv) |
| Add features to a single part | [Edit a panel](EXAMPLES.md#panel-edits) | [Expected counts](EXAMPLES.md#panel-edits) |
| Check a sheet in VCarve | [Transfer and review](EXAMPLES.md#vcarve-walkthrough) | [Toolpath review](upper-review.html) |
| Price a base and upper together | [Plan a small kitchen](EXAMPLES.md#kitchen-plan) | [Interactive assembly](kitchen-example.html) |

For the HTML examples on GitHub, choose **Download raw file** and open the saved file in your browser. Both work offline. [Troubleshoot setup and transfer](EXAMPLES.md#troubleshooting) if the result differs.

### Install or upgrade

1. Finish or cancel pending operations with the current server, then close MCP clients. Keep the old ZIP if you might revert. Back up custom gadgets. [Check the ZIP and client settings](EXAMPLES.md#setup-check).
2. Extract the ZIP. Run the unsigned CarveLink.exe with no arguments from the extracted folder. Verify the archive against SHA256SUMS.txt first. The setup offers to install the server in %LOCALAPPDATA%\CarveLink, the public VCarve Pro 12.5 gadget and a missing entry in an existing Codex config.
3. If necessary choose **Gadgets > Install New Gadget** and select CarveLink.vgadget. Check the client against client.json or codex.toml in the installation folder. Portable clients can launch the absolute path to CarveLink.exe with the argument --stdio. A local stdio client is required.
4. Restart VCarve and the MCP client. Ask for diagnostics and verify matching_gadget. 0.8.0 uses separate queue and inspection files. The 0.8.0 server uses the unchanged 0.6.0 gadget. Verify the match before staging. For portable use create %LOCALAPPDATA%\CarveLink before the first inspection.
5. Run the extracted executable with --rollback to restore files saved during an upgrade made with this installer. Rollback stops if a tracked file has changed. For older backups reinstall the previous ZIP. Use the extracted executable --uninstall to remove installed binaries and matching configuration. Close clients first. Projects, backups, custom entries and modified gadgets may remain. Inspect the client configuration afterward.

### Bring back VCarve edits

Use sync_project for an exported sheet of closed outside vectors. Keep the original stock origin and part order, then put the export in the project Inbox. Review every changed index and bounding box. Repeat the call with its review_id to create a separate project revision. Existing cabinet recipes and VCarve files stay intact. Use the original design tools for sheets with machining operations because a geometry export cannot establish their depths.

Diagnostics reports matched, missing, different or unreadable gadget files. Close older clients before upgrading. The inventory lock file stays in place. Windows releases its lock automatically when the owner exits.

### Cabinet studio

Use shop_standards with a preset name and optional settings. design_cabinet accepts base, upper, pantry, drawer, sink, corner or appliance. Choose the Frameless or FaceFrame standard or save your own. See the [cabinet recipes](EXAMPLES.md#cabinet-recipes) for measurements, limits and sample outputs. Case depth excludes added frames and doors. Choose frame=true, doors=overlay or inset, blind_stop in inches, and a material name. Review assembly.html with the door visibility toggle, rotation and exploded slider. Use edit_cabinet with the returned id and changed settings to save a new revision. Independent edits to cutting files do not change the recipe.

Choose door_style=slab, shaker or raised. The two five-piece styles supply blanks, groove dimensions and a panel schedule. Shape the grooves, joints and raised field separately. Add filler_left, filler_right, finished_ends and decorative_toe for trim. Preview case-side pilots with slide_pattern and door cups with hinge_pattern. Use material_library to save measured stock and prices.

Use hardware_library to save named patterns with measured offsets and drill dimensions. All defaults are examples. The blum_cup template models only the cup of a 35 mm concealed hinge. Check the exact hinge, mounting plate, overlay, height, count, fastener pattern, depth and edge distance with the hardware manufacturer. The two default hinge heights are examples. Use hardware_boring with slide or pilot and measured positions_mm and offsets_mm for custom fastener grids. Markers are circles on DXF and polygons in the gadget. joinery_feature adds blind dados, dowel centers or rectangular mortises, or trims an integral left tenon inside a blank. Match shoulders to the mating part and allow for router radii. Verify all parts and dry-fit before use.

### Kitchen production

1. Use design_cabinet for each design, then plan_kitchen with placements such as [{"cabinet_id":"your-16-char-id","x":0,"y":0,"z":0,"angle":0}]. Reuse an ID for repeats. X is right, Y is up and Z is toward the wall in inches from the minimum corner of the complete bounding box. Rotate 0, 90, 180 or 270 degrees. Account for extra door and frame thickness when aligning backs. The tool rejects overlapping cabinet envelopes. Use check_clearances or read clearance_warnings in the plan. These conservative boxes estimate opening interference. Check actual hinge travel, walls, installation space, mounting and utilities separately.
2. Optional stock_inventory additions take width, height, thickness, material, quantity and remnant. Enter actual usable rectangles with grain along height. The planner groups by stock and cutter and prefers available remnants. Top, bottom, kick, fixed and adjustable shelves, rails and stretchers are rotated to put their span along the grain. Every numbered stock record points to its own single-sheet CarveLink project. Use sheet 1 in that project.
3. Enter price_per_sheet, back_sheet_price, labor_hours, hourly_rate and hardware_prices (hinges, mounting plates, pulls and shelf pins). Nonzero sheet prices override matching saved catalog prices. Missing rates count as zero. The report flags unpriced sheets and hardware, including slide pairs. Fasteners and installation supplies are separate. Open report.html for sheet links, purchasing list, elevation, printable QR part IDs, CSV and interactive exploded assembly. Use the QR contents to look up a row in parts.csv.
4. Planning never consumes stock. After cutting, use commit_stock with plan_id and confirmed=true. Record only measured_remnants you actually retained. Candidate offcuts are layout estimates only. Inventory changes invalidate open plans. The inventory stays local under Documents/CarveLink Projects/Production.

### Try these prompts

- Create a 24 x 34.5 x 24 base_cabinet in 0.72 inch plywood with 0.25 inch deep dados, 0.006 extra fit, a 4 x 3 toe recess and one fixed shelf.
- Create a 24 x 30 x 12 upper_cabinet with two adjustable shelves. Validate each sheet for a 0.25 inch cutter. Show the cut list and estimate material at $65 per case sheet and $35 per back sheet.
- Draw a pantry_cabinet and a separate face_frame. Show the dimensions before cutting. Check hinge, anti-tip and wall attachment requirements separately.
- Make a drawer_cabinet 25 wide, 34.5 high and 20.75 deep with front_heights [7, 11, 16]. Show both case and drawer box projects.

### Workflow

Projects live under Documents/CarveLink Projects. Open overview.html, parts.csv (outside blanks), operations.csv (feature depths and parent vector numbers), assembly.txt and the numbered SVG and DXF files. Case and back use separate projects. Use the project ID and one-based sheet and vector numbers. Never edit plan.json manually.

- **Design** with cabinet (butt joints), door_cabinet, drawer_cabinet, base_cabinet, upper_cabinet, pantry_cabinet, face_frame, panel_layout or draw. Base and upper defaults use 3/4 inch panels, 1/4 inch applied backs and 1/4 inch dado depth. Positive rabbet_depth recesses the back between side panels. With holes_per_row=0 shelves are fixed. Otherwise use 5 mm pins on 32 mm pitch and verify actual pin depth. Measure stock before choosing fit. Square or ease routed corners as needed.
- **Edit a copy** with move_part, add_dados, add_rabbets, add_shelf_pins, hinge_cups, add_dogbones or optimize_nesting. Use the returned ID. The operation schedule governs subsequent edits. Check original assembly notes after changes. Dogbones modify square reentrant outline corners only. Rotation applies to the entire layout and is off by default.
- **Review** with list_projects, sheet_parts, estimate_material, generate_cutlist, validate_geometry and preview_profile. The preview checks margins and outside-part spacing. It excludes holes and pockets from outside offsets. It does not simulate machine motion, tool reach, inside corner radii, clamps, tabs or workholding. The tool database reader tools reports native geometry codes when present.
- **Transfer** to a disposable, empty single-sided job with lower-left XY datum, zero offset and correct stock. Run Gadgets > CarveLink with no pending request, then inspect_job and validate_job. Stage one sheet with stage_sheet. Run the gadget again within 10 minutes. Check queue_status and use cancel_pending for unused or expired operations. The gadget checks the live job before inserting geometry. Inspect partial results before retrying. The inch DXFs are also usable directly with VCarve.
- **Native toolpaths are experimental.** Run the idle gadget when switching jobs. tracked_imports lists known imports. support_report lists recent errors. Enable optional daily GitHub checks on diagnostics with check_updates(automatic=true). Select only the intended imported vectors in VCarve. Run the idle gadget to record the selection before stage_profile, stage_pocket or stage_drilling. Run the gadget again and choose the matching tool. Use the designed depth for each feature and the project cutter for profiles and pockets. Only OUTSIDE blind profiles are supported. Check tool diameter, feeds, speeds, tip allowance, start depth, layer, units and simulation in VCarve. Blind operations only. No automatic through-cuts, G-code export or machine control.

### Reviewed toolpath batches in 0.8.0

1. Generate a cabinet. Call plan_toolpaths with the case project ID and sheet number. Open the returned local HTML review. For the default upper, expect 76 drill markers and four dado pockets. Outside profiles are excluded unless you supply profile_depth_inches. A profile is a blind pass only. The preview shows geometry and order. It does not simulate tool motion.
2. Use the transfer workflow above. Run the gadget to import the sheet into a disposable blank VCarve job. The gadget refreshes its inspection after each successful operation. Use wait_for_job with the previous modified value to wait for a newer snapshot for up to 30 seconds. The host still requires a manual gadget launch.
3. Confirm the review with the operator. Call stage_toolpaths with the same arguments and review_id. Only the inspected unedited CarveLink import with no selection and no existing toolpaths can be batched. The planned cutter must match the import.
4. Run the gadget once. Approve each tool in order. The gadget checks every tool before calculating any path, selects matching imported vectors by layer and depth, and clears its selection afterward. Cancelling a tool leaves the batch pending. Check the actual toolpaths in VCarve preview. There is no export or machine control.
5. Use tools with limit and offset to read local database presets. Feed, plunge, spindle and pass depth fields reflect database entries. Rate and length codes are native. Check units, material and machine in VCarve. Missing data is not a cutting recommendation.
6. To remove the latest unchanged import, confirm removal with the operator and call undo_import with the project, sheet and confirmed=true. Run the gadget. Existing paths, additional or edited vectors, or a selection block removal. Empty layers remain. For a failed batch review completed_groups in execution_history and inspect the host before starting over.

### Request history and recovery

Run execution_history for archived requests. Before a request starts, a failed check or a cancelled tool picker leaves it pending. Cancel it with cancel_pending. After work starts, a host error marks it failed and may leave partial edits. Inspect the drawing and use VCarve undo or discard the disposable job before restaging. A crash can leave a running record. Close VCarve and check partial work before using acknowledge_interruption with its token and confirmed_host_closed. No operation replays automatically. Archives in %LOCALAPPDATA%\CarveLink contain local geometry. Keep backups private.

### Import and compatibility

| Environment | Status |
| --- | --- |
| Windows, local stdio | Packaged MCP integration tested |
| VCarve Pro 12.5 | 12.511 live inch job verified with a 48 x 96 x 0.75 test sheet, 86 vectors and three native toolpaths in 3D preview. Live metric import measured 30 x 78 mm and undo restored a blank job. The 0.8 pear imported as four vectors at 279.4 x 406.4 mm. |
| Aspire, other VCarve versions, hosted clients | Unverified |
| Clean Windows install, post-processing and machining | Unverified |

Use import_drawing for simple outside shapes under Documents/CarveLink Projects/Inbox. Accepts plain SVG polygons and rectangles with a same-aspect viewBox scaled to stock or closed straight 2D DXF polylines in inches. Flatten styles and visibility first. Generated multi-operation DXFs with circles are for direct VCarve use. Reopen the project ID to retain operation data. Legacy mixed drawings have no reliable operation labels. Regenerate these before staging. Old rectangular projects can still be opened. Keep new project copies separate from 0.2.

### Build on Windows with Python 3.12

    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe -m pytest -q
    .venv\Scripts\python.exe -m PyInstaller --noconfirm --onefile --name CarveLink --add-data "CarveLink.lua;." --collect-data mcp --copy-metadata mcp carvelink.py
    .venv\Scripts\python.exe integration.py
    .venv\Scripts\python.exe install_check.py dist/CarveLink.exe
    .venv\Scripts\python.exe package.py

The integration suite exercises MCP requests in a disposable directory, including simulated job snapshots. See CONTRIBUTING.md for release checks.
