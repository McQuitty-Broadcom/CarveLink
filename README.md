# CarveLink 0.3 alpha

Local MCP server and Lua gadget for VCarve Pro 12.5 on Windows. Design cabinets in inches, inspect numbered sheets and send one drawing at a time to VCarve. Independent project by Thomas McQuitty (@chipset), MIT licensed. Vectric software and tool databases are not distributed.

**[Download the Windows ZIP](https://github.com/McQuitty-Broadcom/CarveLink/releases/download/v0.3.0-alpha/CarveLink-0.3-Windows.zip)** | [Changes](CHANGELOG.md) | [Safety and reporting](SECURITY.md)

![Example of an upper cabinet with dados and two pin rows per side](upper-example.svg)

### Install or upgrade

1. Close MCP clients. Finish or cancel legacy pending operations before upgrading. Keep the old ZIP if you might revert. Back up custom gadgets.
2. Extract the ZIP. Run the unsigned CarveLink.exe with no arguments from the extracted folder. Verify the archive against SHA256SUMS.txt first. The setup offers to install the server in %LOCALAPPDATA%\CarveLink, the public VCarve Pro 12.5 gadget and a missing entry in an existing Codex config.
3. If necessary choose **Gadgets > Install New Gadget** and select CarveLink.vgadget. Check the client against client.json or codex.toml in the installation folder. Portable clients can launch the absolute path to CarveLink.exe with the argument --stdio. A local stdio client is required.
4. Restart VCarve and the MCP client. Ask for diagnostics and verify matching_gadget. 0.3 uses separate queue and inspection files. Do not mix gadget and server versions. For portable use create %LOCALAPPDATA%\CarveLink before the first inspection.
5. Run the extracted executable with --rollback to restore saved previous binaries after an upgrade, or --uninstall to remove installed binaries and matching configuration. Close clients first. Projects, backups, custom entries and modified gadgets may remain. Inspect the client configuration afterward.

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
- **Native toolpaths are experimental.** Select only the intended vectors in VCarve. Run the idle gadget to record the selection before stage_profile, stage_pocket or stage_drilling. Run the gadget again and choose the matching tool. Check tool diameter, feeds, speeds, tip allowance, start depth, layer, units and simulation in VCarve. Blind operations only. No automatic through-cuts, G-code export or machine control.

### Import and compatibility

| Environment | Status |
| --- | --- |
| Windows, local stdio | Packaged MCP integration tested |
| VCarve Pro 12.5 | Target host. New Lua adapter tested with simulated jobs only |
| Aspire, other VCarve versions, hosted clients | Unverified |
| Clean Windows install, post-processing and machining | Unverified |

Use import_drawing for simple outside shapes under Documents/CarveLink Projects/Inbox. Accepts plain SVG polygons and rectangles with a same-aspect viewBox scaled to stock or closed straight 2D DXF polylines in inches. Flatten styles and visibility first. Generated multi-operation DXFs with circles are for direct VCarve use. Reopen the project ID to retain operation data. Legacy mixed drawings have no reliable operation labels. Regenerate these before staging. Old rectangular projects can still be opened. Keep new project copies separate from 0.2.

### Build on Windows with Python 3.12

    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe -m pytest -q
    .venv\Scripts\python.exe -m PyInstaller --noconfirm --onefile --name CarveLink --add-data "CarveLink.lua;." --collect-data mcp --copy-metadata mcp carvelink.py
    .venv\Scripts\python.exe integration.py
    .venv\Scripts\python.exe package.py

The integration suite exercises MCP requests in a disposable directory, including simulated job snapshots. See CONTRIBUTING.md for release checks.
