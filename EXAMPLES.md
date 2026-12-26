# CarveLink 0.8.0 worked examples

Start with the [upper cabinet](#upper-cabinet) to check a new installation. Start with the [base cabinet](#base-cabinet) if you want to see how actual plywood thickness affects a joint. Both examples save files locally. Only the [VCarve walkthrough](#vcarve-walkthrough) queues work for the gadget.

[Setup](#setup-check) · [Output files](#reading-the-output) · [Base](#base-cabinet) · [Upper](#upper-cabinet) · [Panel edits](#panel-edits) · [VCarve](#vcarve-walkthrough) · [Kitchen](#kitchen-plan) · [Troubleshooting](#troubleshooting) · [README](README.md)

The quoted prompts are ready to paste into a connected MCP client. JSON blocks show tool arguments or selected results. Use inches unless a field ends in `_mm`. Sheet and vector numbers start at **1**. The examples use 48 × 96 in sheets and a 0.25 in project cutter. These dimensions and prices are examples. Measure your stock, tooling and hardware before adapting a design.

## Setup check

1. Download the Windows ZIP and `SHA256SUMS.txt` from the [same release](https://github.com/McQuitty-Broadcom/CarveLink/releases/tag/v0.8.0-alpha). In File Explorer, open the download folder and choose **Open in Terminal**. Run these commands in PowerShell.

   ```powershell
   Get-FileHash .\CarveLink-0.8.0-Windows.zip -Algorithm SHA256 | Select-Object -ExpandProperty Hash
   Select-String -Path .\SHA256SUMS.txt -SimpleMatch "CarveLink-0.8.0-Windows.zip"
   ```

2. Compare all 64 hash characters, ignoring letter case. Stop if they differ. Extract the archive and follow [Install or upgrade](README.md#install-or-upgrade). The executable is unsigned. Running it without arguments starts setup. The MCP client launches it with `--stdio` for normal use.
3. If setup installed only the local files, use **Gadgets → Install New Gadget** in VCarve Pro 12.5 and select the extracted `CarveLink.vgadget`. In File Explorer, enter `%LOCALAPPDATA%\CarveLink` and find `codex.toml` or `client.json`. These snippets contain the absolute path for your account. Merge the CarveLink entry into your client's configuration, keeping other servers intact. For Codex, check `%USERPROFILE%\.codex\config.toml` for an existing `[mcp_servers.carvelink]` entry before adding one.
4. Restart VCarve and the MCP client. Ask the client to check the connection.

> Run CarveLink diagnostics and queue_status. Show the server version, installed version, gadget match, Codex configuration and queue. Leave any pending work alone.

For the standard Codex installation, look for these fields.

```json
{
  "version": "0.8.0-alpha",
  "installed_version": "0.8.0-alpha",
  "installed": true,
  "matching_gadget": true,
  "codex_config": true,
  "queue": "Idle",
  "legacy_queue": false
}
```

`codex_config` checks the default installed path and Codex entry. A portable or different client may report `false`. An unverified installed version means the running program could not be matched to the installed executable. Resolve mismatches before transferring work.

## Reading the output

A cabinet has multiple identifiers. Keep the names with the numbers when you copy a result into another conversation.

| Returned value | What it identifies | Where to use it |
| --- | --- | --- |
| `case.project` or `back.project` | A set of cutting sheets for one stock thickness | Pass as `project` to `sheet_parts`, `validate_geometry`, `generate_cutlist` or `stage_sheet` |
| `case.overview` or `back.overview` | Path to that project's `overview.html` | Open in a web browser to review sheet numbers and bounds |
| `design_cabinet.id` | An editable cabinet recipe | Pass as `cabinet_id` to `edit_cabinet` or a kitchen placement |
| `plan_toolpaths.review_id` | One reviewed operation schedule | Use with the same project, sheet and profile depth in `stage_toolpaths` |
| `plan_kitchen.id` | A production plan | Use as `plan_id` only when recording actual stock use |

Open `%USERPROFILE%\Documents\CarveLink Projects` or follow the returned `directory`. Lost a cutting project ID? Ask for `list_projects` and compare the sheet dimensions and overview before choosing a project.

| File in a cutting project | What to check |
| --- | --- |
| `parts.csv` | One row per outside blank. X and Y locate the lower-left corner of its bounding box on the sheet. |
| `cutlist.csv` | Created by `generate_cutlist`. Groups matching blanks by name and size. Use the quantity column to count parts. |
| `operations.csv` | One row per vector. A feature's `parent` refers to the outside vector on that sheet. Depth and center coordinates are in inches. |
| `assembly.txt` | Inside faces, joint locations, stock and fit notes for the original design. Recheck after vector edits. |
| `1.svg`, `1.dxf` | Sheet 1 geometry. Use the project ID for a tracked gadget transfer. A manual DXF import cannot stand in for the tracked import. |

## Base cabinet

> Use CarveLink base_cabinet to make a 24 in wide, 34.5 in high, 24 in deep base. Use 0.72 in plywood, a 0.25 in applied back, 0.25 in deep dados, 0.006 in extra fit, one fixed shelf and a 4 in high by 3 in deep toe recess. Validate every sheet. Generate the case and back cut lists. Estimate each project at $65 per case sheet and $35 per back sheet. Stop before staging.

The input to `base_cabinet` is equivalent to the following.

```json
{
  "width": 24, "height": 34.5, "depth": 24,
  "thickness": 0.72, "back": 0.25, "rabbet_depth": 0,
  "dado_depth": 0.25, "fit": 0.006,
  "shelves": 1, "holes_per_row": 0,
  "toe_height": 4, "toe_depth": 3
}
```

**Expected output** · Seven case blanks on two sheets and a separate 24 × 30.5 × 0.25 in back. The [case cut list](base-cutlist.csv) has six data rows because the two stretchers share a row.

```csv
name,width,height,thickness,quantity
Left,23.75,34.5,0.72,1
Right,23.75,34.5,0.72,1
Bottom,23.06,23.75,0.72,1
Fixed,23.06,23.75,0.72,1
Stretcher,22.56,4.0,0.72,2
Kick,22.56,4.0,0.72,1
```

| Project and sheet | Outside blanks | Dados | Sheet cost |
| --- | ---: | ---: | ---: |
| Case 1 | 3 | 4 | $65 |
| Case 2 | 4 | 0 | $65 |
| Back 1 | 1 | 0 | $35 |
| **Total** | **8** | **4** | **$165** |

**Check the joint.** The slot width is 0.72 + 0.006 = **0.726 in**. The extra fit is added once. The bottom spans 24 − 2 × 0.72 + 2 × 0.25 = **23.06 in**. Both sides have dados starting 4.25 and 19.015 in above the side bottom. Check the mirrored toe recesses in the sheet drawing. Bounding sizes in a cut list cannot show a notch.

The sheet cost counts full sheets in the generated layout. For multiple cabinets, use [shared nesting](#kitchen-plan) to estimate purchases together.

## Upper cabinet

> Use CarveLink upper_cabinet with its defaults for a 24 × 30 × 12 in upper, two adjustable shelves and an applied back. Validate case sheet 1, generate its cut list, and estimate the case at $65 per sheet and the back at $35 per sheet. Return both overview links and the case operation counts. Do not stage anything.

Call `upper_cabinet` with `{}` for this example. The case uses 0.75 in panels. The back uses 0.25 in stock. The case sheet's `validate_geometry` result is shown below.

```json
{
  "operations": {
    "PROFILE_OUTSIDE": 6,
    "DADO": 4,
    "SHELF_PIN_5MM": 76
  },
  "cutter": 0.25
}
```

**Read the drawing.** Each side has a top dado, a bottom dado and two rows of 19 holes. That gives 2 × 2 × 19 = **76 holes**. With four supports per shelf, the two shelves use **eight pins**. The 5 mm holes use 32 mm pitch, a 37 mm inset from each end of the usable depth and a 10 mm example depth. Check the actual pin and drill before use.

[View the sheet drawing](upper-example.svg) · [Open all six blanks](upper-parts.csv) · [Open all 86 vectors](upper-operations.csv)

In the operations CSV, vector **5** is `Left`. Vectors **7** and **8** are its dados. Vector **9** is the first pin hole on that side. All three rows refer back to parent **5**. The hole depth of approximately 0.393701 in is 10 mm. The center coordinates are measured on the sheet.

The case uses **38.2%** of one sheet by gross profile area. The separate back uses one sheet, bringing this standalone estimate to **$100**. Unused area may be split into multiple pieces.

### Compare shelf options

> Make two more copies with upper_cabinet. Keep two shelves. Set holes_per_row to 15 on the first and 0 on the second. Compare the new case operations with the default. Keep each project ID with its counts.

| `holes_per_row` | Shelf type | Pin holes | Dados | Outside blanks |
| ---: | --- | ---: | ---: | ---: |
| 19 | Adjustable | 76 | 4 | 6 |
| 15 | Adjustable | 60 | 4 | 6 |
| 0 | Fixed | 0 | 8 | 6 |

Setting zero adds a dado at each end of both fixed shelves. The top and bottom dados stay in place.

## Panel edits

> Use panel_layout for one part named Side, 12 in wide and 32 in high in 0.75 in stock. Call sheet_parts to find its index. Add dados at offsets [1, 28] using add_dados. On the returned copy add_shelf_pins with count 15. Validate the newest copy and show all three project IDs. Leave VCarve alone.

| Step | Project to use | Result on sheet 1 |
| --- | --- | --- |
| `panel_layout` | New project | One outside blank at index 1 |
| `add_dados` | Original project, sheet 1, index 1 | Two 0.75 in wide, 0.25 in deep dados measured up from the part bottom |
| `add_shelf_pins` | Project returned by `add_dados`, sheet 1, index 1 | Two rows of 15 holes, both dados and the outside blank |

The last project has **33 vectors**. If the dados disappeared, check whether the pin operation used the original project ID. Edits save copies. For a layout with more parts, look up the outside vector index again after moving or nesting parts.

## VCarve walkthrough

Use the **default upper case** from the [upper example](#upper-cabinet). Leave the back in its own project. This exercise ends at VCarve preview. Native toolpaths are experimental. CarveLink does not post G-code or operate a machine.

### 1. Review the plan with VCarve closed

> For the default upper case project, run plan_toolpaths on sheet 1 with no profile depth. Return the preview link and review_id. List the groups in order and stop.

Open the returned preview. Compare it with the [sample toolpath review](upper-review.html). On GitHub, select **Download raw file** and open the saved HTML locally. The sample's IDs belong to a disposable project. Use the IDs from your own run.

| Order | Layer | Operation | Vectors | Depth in inches | Tool diameter in inches |
| ---: | --- | --- | ---: | ---: | ---: |
| 1 | `SHELF_PIN_5MM` | DRILL | 76 | 0.393701 | 0.196850 |
| 2 | `DADO` | POCKET | 4 | 0.250000 | 0.250000 |

The six gray outlines are excluded from this plan. The drawing shows geometry and order. It cannot simulate tool motion or workholding.

**Optional comparison** · Run `plan_toolpaths` again with `profile_depth_inches` set to `0.125` for a third group containing six shallow outside profiles. This is a blind pass in the example stock. It leaves the parts attached. The new plan has its own review ID. Continue below with the original two-group plan.

### 2. Inspect an empty job

1. Ask for `queue_status`. Wait for `Idle` before using the gadget to inspect. If a request is pending, running the gadget can apply it.
2. Open a disposable **single-sided** job in VCarve Pro 12.5. Use inches, width **48**, height **96**, thickness **0.75**, lower-left XY datum and zero offset. Leave it empty with no selection or toolpaths.
3. Choose **Gadgets → CarveLink**. Return to the client and ask for an inspection.

> Run inspect_job, then validate_job for the default upper case project, sheet 1, cutter 0.25. Show the stock dimensions, datum_ok, blank, selected and toolpaths. Stop if any check fails.

The blank snapshot should include these values.

```json
{
  "width": 48, "height": 96, "thickness": 0.75,
  "units": "inches", "datum_ok": true,
  "blank": true, "selected": 0, "toolpaths": []
}
```

`inspect_job` reads the gadget's most recent snapshot. After switching drawings, run the idle gadget again. A snapshot older than ten minutes needs refreshing.

### 3. Transfer geometry

> Stage only sheet 1 of the validated upper case using stage_sheet. Show queue_status. Leave toolpaths for later.

A queued request begins with `SHEET`. In the same blank job, run **Gadgets → CarveLink** within ten minutes. Then ask for `queue_status`, `execution_history` and `inspect_job`. Look for a completed sheet request, `Idle`, `blank=false` and a `sheet_key` made from your case project ID followed by `S1`. Check the 86 vectors in VCarve. An idle queue alone cannot distinguish success from cancellation.

### 4. Preview the reviewed batch

Leave the import unchanged. Clear the selection and check there are zero existing toolpaths. If the snapshot needs refreshing, run the gadget while the queue is idle. After reviewing the two-group plan, use the following prompt.

> Stage the two-group plan I reviewed with stage_toolpaths. Use my original default upper case project, sheet 1 and the matching review_id. Omit profile_depth_inches. Show queue_status and stop.

The request should start with `BATCH`. Run **Gadgets → CarveLink** again. Verify each local tool against the schedule. If the tools or settings differ, cancel and inspect the queue. Review the calculated drilling and pocket paths in **Preview Toolpaths**. Check depths, drill-tip allowance, units, feeds, speeds, clamps and stock against the actual setup. End this exercise at preview.

For a single selected operation, use the [manual selection workflow](README.md#workflow). The batch workflow requires an empty selection.

## Kitchen plan

Use `design_cabinet` for editable recipes. This example starts fresh with the built-in settings, no preset overrides and an empty stock inventory. The base uses **0.75 in** stock here so it can share sheets with the upper. Existing stock can change the sheet count and purchase estimate. Keep your inventory intact.

### Create and revise cabinets

> Read shop_standards for Default and show any overrides. Use design_cabinet to create a default base and a default upper with options {"doors":"overlay","blind_stop":1}. Keep their cabinet IDs. Make a separate revision of the upper with edit_cabinet and changes {"width":26}. Show both upper preview links. Keep the original 24 in upper for the kitchen.

The revised upper has a new ID and the original remains available. The original upper's hardware list calls for eight shelf pins, four hinges, four mounting plates and two pulls. Check the actual hinge pattern, plate and quantities before using any hardware template. The 1 in stop leaves a shoulder at the front of the dado.

### Plan and price the original pair

> Use plan_kitchen with the default base at (0, 0, 0) and the original 24 in upper at (0, 54, 11.25), both at 0 degrees. Price the main sheets at $65 each and backs at $35 each. Allow 3 hours at $40 per hour. Use $0.25 per shelf pin, $5 per hinge, $2 per mounting plate and $4 per pull. Return the report, layout, assembly and labels links plus costs and unpriced items. Do not commit stock.

The equivalent `plan_kitchen` arguments follow. Replace both placeholders with the cabinet IDs from the first step.

```json
{
  "placements": [
    {"cabinet_id": "<base-id>", "x": 0, "y": 0, "z": 0, "angle": 0},
    {"cabinet_id": "<original-upper-id>", "x": 0, "y": 54, "z": 11.25, "angle": 0}
  ],
  "price_per_sheet": 65, "back_sheet_price": 35,
  "labor_hours": 3, "hourly_rate": 40,
  "hardware_prices": {"shelf pins": 0.25, "hinges": 5, "mounting plates": 2, "pulls": 4}
}
```

X runs right, Y runs up and Z runs toward the wall. The upper's depth including the overlay is 12 + 0.75 = 12.75 in. Starting at Z = 11.25 aligns both backs at 24 in. These coordinates illustrate the layout. Check installation clearances, wall support, utilities and door swings separately.

**Expected output** · The example uses two 0.75 in sheets and one shared 0.25 in back sheet.

```json
{
  "parts": 17,
  "unpriced": [],
  "costs": {"labor": 120.0, "material": 165.0, "hardware": 38.0, "total": 323.0}
}
```

**Explore the result.** Download the [interactive assembly example](kitchen-example.html) with **Download raw file** and open it in a browser. Choose **Front**, check **Hide fronts** to see the shelves, then choose **Isometric** and drag **Explode**. The assembly illustrates the parts. Use the sheet operations for bores and joinery.

| Open from `report.html` | What to do |
| --- | --- |
| `layout.html` | Compare the plan and front elevation. Verify which cabinet is C1 and which is C2. |
| Stock schedule | Follow a sheet's cutting project link. Each kitchen stock record points to **sheet 1** of its own project, even for stock record 2 or 3. |
| `labels.html` and `parts.csv` | Match a QR label's text to the QR column to find its cabinet, stock sheet and vector. |
| `hardware.csv` | Check quantities, unit prices and any unpriced items, which contribute zero to the estimate. |

The estimate covers new sheet purchases, priced hardware and entered labor. Existing stock carries zero new purchase cost. Budget separately for other supplies and installation. Planning leaves inventory quantities unchanged. Only use `commit_stock` after cutting and confirming actual consumption. Record measured remnants only. Replan if the inventory has changed.

## Review exported edits

Export closed outside vectors in original part order from VCarve into Documents/CarveLink Projects/Inbox as edit.dxf. Keep the job origin and export with declared inch units. For SVG, export the full stock at actual size. Request sync_project with project, sheet and filename edit.dxf. Check the returned part names, indices and before/after bounds against the drawing. Repeat with review_id only after checking. A revision has its own project ID and revision.json. No changes are applied to the original.

## Curved artwork

See the [artwork guide](ARTWORK.md) for the pear board, charcuterie board, tray, sign, box and Adirondack back slats. Use the new artwork tools for curves.

## Organic outlines

Save [leaf-example.svg](leaf-example.svg) in Documents/CarveLink Projects/Inbox. The same file ships with the Windows ZIP.

> Use CarveLink import_drawing on leaf-example.svg with width 18, height 10 and thickness 0.75. Show me the first sheet, dimensions and preview_profile. Keep it local.

Expect one outside profile named Shape0. The outline measures 14 by about 7.463 inches. Its left edge is 2 inches from the left side of the blank. The SVG contains a single 128-point polygon. The green fill is for display.

For a new shape, ask for a closed outline with the draw tool. Use ordered XY points in inches, a lower-left origin, no self-intersections and enough room for the cutter. For artwork from another editor, flatten curves into short segments before export. Supply plain polygons in an SVG with the same aspect ratio as the stock, or closed straight 2D DXF polylines in inches. Inspect the profile at full size. This draw and import_drawing workflow accepts straight segments. Use import_artwork for Béziers.

## Cabinet recipes

Call design_cabinet for each recipe. The result includes a cabinet id, the assembly preview and separate projects for each stock group. Reuse the id with edit_cabinet to make a copy. Review every sheet in every group before transfer. Examples use inches except fields ending in _mm.

### Shaker or raised pair

~~~json
{"kind":"upper","standard":"FaceFrame","options":{"doors":"inset","door_style":"shaker","hinge_pattern":"blum_cup"}}
~~~

The default 24 by 30 upper produces 21 parts including the back and face frame. Each leaf measures 10.3125 by 26.75. Look for four stiles, four rails, two 6.1875 by 22.625 panels and four 35 mm cup locations. Rails butt between the stiles. Plan your joint method before sizing any tenons. Groove depth defaults to 0.25, tongue thickness to 0.25, and allowance to 0.0625 per edge. Check movement for your stock.

Set door_style to raised to use full-thickness panel blanks. The exposed field is 3.8125 by 20.25 with raise_width of 1. The preview shows a stepped approximation. The schedule gives field dimensions. Machine grooves, sticking and edge profiles separately. Choose measured hinge_heights_mm from the bottom and verify the hardware load rating.

### Drawer base with trim

~~~json
{"kind":"drawer","standard":"Frameless","options":{"drawer_heights":[6,10,14],"slide_pattern":"slide","decorative_toe":true,"finished_ends":"both","filler_left":1}}
~~~

Expect three overlay fronts, 15 box parts, 12 case-side pilot circles, four trim pieces and three slide pairs. The complete kitchen cut list has 29 parts. The toe skin fits over the kick between the sides. Finished ends cover the case above the toe. Front heights run top to bottom. Include one reveal above and below and one between each front. Box floors attach underneath. Confirm slide travel, fasteners, front positions and side gaps against your hardware.

Use hardware_library with a custom template name and settings such as {"pattern":"slide","offsets_mm":[37,261],"diameter_mm":3,"depth_mm":10}. Use that name in slide_pattern. The example places holes 25 mm above each box floor from the front of each case side. The hinge equivalent uses pattern blum_cup with one center offset, diameter 35 and a measured depth. Only the cup is laid out. Built-in measurements are examples.

### Special cases

| kind | Example options | Expected result and limits |
| --- | --- | --- |
| corner | {"blind_side":"right","blind_width":18} | 42 inch frameless blind base with a cover on the right and two overlay leaves on the left. Check the return and fillers. |
| sink | {"doors":"overlay","door_style":"shaker"} | 36 inch open-back base. Verify stretchers, sink, taps, bracing and plumbing before cutting. No sink cutout is supplied. |
| appliance | {"appliance_width":25,"appliance_height":28,"appliance_depth":23} | Open-back bay. The default frameless clear opening is 28.5 by 28.75 with 23.75 usable depth. Supply all three required clearances including gaps, or omit all three. Check supports and manufacturer ventilation requirements. |

### Stock and opening checks

1. Call material_library with profile Birch and settings {"thickness":0.71,"back":0.25,"fit":0.006,"sheet_width":48,"sheet_height":96,"price_per_sheet":67,"back_sheet_price":29}. Pass material_profile Birch to design_cabinet. Explicit options override preset and catalog values. Use plan_kitchen sheet_width and sheet_height to specify purchased stock sizes for the combined plan.
2. Recipes retain their original measurements and prices on edits. Changes to stock settings clear catalog pricing. Back thickness uses the back price, main thickness uses the sheet price. Other thicknesses need a plan price or a separate estimate. A nonzero plan price overrides the catalog. Check unpriced_sheets, hardware and purchasing sizes before quoting.
3. Use check_clearances with a drawer base at x=0, y=0, z=30, angle=0 and a sink base at x=0, y=0, z=0, angle=180. Use the returned cabinet IDs as cabinet_id. Expect warnings that the drawers may hit the sink base. Move the drawer bank farther away and recheck. Positions include trim, frames and fronts in the closed envelope.
4. plan_kitchen repeats these checks and shows them in layout.html and report.html. Closed overlaps block planning. Front conflicts are advisory. Rectangles approximate 90 degree swings and nominal slide travel, including concurrent opening. They can overestimate interference and omit projection beyond the hinge side, handles, walls, appliances and hardware-specific travel. Verify clearances before fabrication.

## Troubleshooting

| Symptom | What to check next |
| --- | --- |
| CarveLink tools are missing | Check the absolute executable path and `--stdio` argument. Restart the MCP client after changing its configuration. |
| `matching_gadget` is false | Install the gadget from the same release in VCarve Pro 12.5, restart VCarve and repeat diagnostics. |
| `Run Gadgets > CarveLink in an open job first` | Confirm an idle queue, open the intended job and run the gadget. Reading the snapshot cannot launch VCarve. |
| `Sheet mismatch` | Compare width, height and thickness with `sheet_parts`. Check that you chose the case project rather than the thinner back. |
| `Inspect a blank job first` | Use a new disposable job with zero vectors, selections and paths. Keep the original drawing intact. |
| `Plan changed. Review again.` | Generate a new preview for the intended sheet and depth. Read it before using its new review ID. |
| `Expired` or a cancelled tool picker | Inspect `queue_status`. Use `cancel_pending` for an unwanted unapplied request. Reinspect before staging again. |
| Failed or interrupted batch | Check `execution_history` and `completed_groups` for partial work. Inspect VCarve before retrying. Follow [recovery instructions](README.md#request-history-and-recovery) for a running record after a crash. |

To remove an unchanged test import **before creating paths**, confirm the project and sheet with the operator. With no selection, edits or toolpaths, request `undo_import` with `confirmed=true` and run the gadget. Empty layers remain. Cancelling a pending request only removes the queued work.
