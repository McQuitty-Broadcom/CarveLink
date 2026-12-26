# CarveLink · 0.2 alpha

Thomas McQuitty · GitHub @chipset · MIT

Independent Windows project for VCarve Pro 12.5. Requires a licensed VCarve installation for live drawing. No Vectric software included. No dependency on AspireMCP. Uses the Python MCP SDK and third-party packages under their respective licenses.

## Try it locally

Extract the Windows ZIP and run CarveLink.exe without arguments for interactive setup. It is unsigned. The setup copies itself to %LOCALAPPDATA%/CarveLink and attempts to add CarveLink.lua under Public Documents/Vectric Files/Gadgets/VCarve Pro V12.5/CarveLink. Write access is required. Setup offers to append an entry to an existing Codex config and creates client.json for other local stdio clients. Restart the client and VCarve. For a portable server, skip setup and configure the absolute path of CarveLink.exe with argument --stdio. Hosted clients without local process support need a separate integration.

If setup cannot write the public gadget folder, use Gadgets > Install New Gadget with CarveLink.vgadget. If the client configuration is protected, review the codex.toml snippet under %LOCALAPPDATA%/CarveLink and add it once to the user config. The server also works without the gadget via DXF.

## Cabinet examples

- For a three-drawer case, call drawer_cabinet with width 25, height 34.5, depth 20.75 and front_heights [7, 11, 16]. Defaults use 0.75 case stock, 0.5 box stock, 18 inch slides with 0.5 clearance per side and 0.125 reveals. Heights must sum to case height after adding all gaps. Open the case and boxes overview.html files separately. The example is a cabinet only, without casters or countertop.
- For a pair of slab doors, call door_cabinet with width 30, height 36, depth 20 and shelves 1. Both cabinet styles include the applied back in the case depth. Add the front thickness and hardware projection for total depth. Check hardware templates before machining.
- Ask your client to make an open cabinet 25 wide, 34.5 high and 20.75 deep with two fixed shelves from 0.75 plywood. Review all sheets under Documents/CarveLink Projects. Dimensions are inches. Each project includes a printable overview.html, DXF, SVG, parts.csv and plan.json. Cabinet projects include assembly notes. Rectangular nesting preserves orientation and uses equal margins and part spacing. Choose spacing for cutter diameter, tabs and clamps. Moved parts and drawn polygons need manual overlap checks.

## Transfer to VCarve

1. Start with a disposable blank single-sided sheet, lower-left datum, zero offset, matching width, height and thickness. Review the numbered SVG.
2. Ask the client to stage_sheet for one project and sheet. Only one pending drawing is allowed across local clients.
3. Run Gadgets > CarveLink manually on the correct sheet. The experimental adapter reads numeric outlines once and returns. Check layer and dimensions. If interrupted, inspect partial results before retrying. Use cancel_pending to remove an unused entry.
4. Repeat for each sheet. Fallback: import the numbered DXF files in inches into separate blank sheets.

There is no network listener or arbitrary Lua runner. Anyone with write access to the user queue could change the pending drawing. Inspect results. Only stage trusted files. See the validation section for tested operations.

## Limits

- import_drawing accepts Inbox files under the project root. Use straight closed DXF polylines in inches or simple SVG polygons and rectangles with a viewBox. SVG scales to supplied stock dimensions. No curve support.
- tools reads up to 500 raw tool geometry rows from the default 12.5 database. Database codes are left unchanged.
- preview_profile draws outside cutter centerlines only. It does not simulate material removal or detect collisions. No machine code or automatic machine operation.
- Experimental native profile requests use stage_profile with side OUTSIDE, INSIDE or ON and depth_inches. Start with a disposable job, select the intended vectors, run CarveLink and choose an end mill in VCarve. Only partial depths are supported. Cancel outstanding requests with cancel_pending after an aborted operation. Verify the tool, units, stock, cut depths, feeds and workholding in VCarve. Never run unverified paths.
- inspect_job reads a timestamped snapshot of sheet dimensions and toolpath names written during the last gadget invocation. It may be stale.
- sheet_parts reports indexed bounding boxes. move_part creates a new layout without assembly notes. Keep the original notes. Offset previews assume independent outside contours.

## Validation

The Windows MCP executable was exercised over stdio with all 15 tools. The three-drawer demo was imported via DXF and saved in VCarve Pro 12.511 on three 48 ? 96 sheets, with 7, 1 and 15 parts respectively.

Live test on VCarve Pro 12.511 with the Windows package installed on a development machine

- Installed CarveLink.vgadget through Gadgets > Install New Gadget. The installed Lua file matched the packaged source.
- Staged the first cabinet sheet through the local MCP server. On a blank 48 ? 96 ? 0.75 inch sheet the gadget drew seven outlines spanning 45.75 ? 91.5 inches. The queue returned to Idle.
- With those vectors selected, tested an OUTSIDE profile 0.125 inch deep using an existing quarter-inch end mill in the tool selector. The toolpath name appeared in inspect_job after the gadget ran. No machine code was exported or run. These settings were used only to test the software.
- Verified the Codex configuration by starting the installed server with its registered command and arguments. All 15 tools were advertised.

A fresh Windows installation, other VCarve releases, actual machining, and other profile modes remain unverified. Restart your MCP client after setup to load the newly registered server.

## Build on Windows with Python 3.12

    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe -m pytest -q
    .venv\Scripts\python.exe -m PyInstaller --noconfirm --onefile --name CarveLink --add-data "CarveLink.lua;." --collect-data mcp --copy-metadata mcp carvelink.py
    .venv\Scripts\python.exe smoke.py
    .venv\Scripts\python.exe integration.py
    .venv\Scripts\python.exe package.py

The smoke test starts the executable via stdio and writes a sample cabinet project. Review third-party notices and test setup on a clean machine before binary distribution. To uninstall, close clients, remove only the carvelink config entry, its gadget directory and the CarveLink folder under LocalAppData. Projects are separate.
