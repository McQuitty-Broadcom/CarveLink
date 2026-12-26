# Changes

## 0.8.1-alpha
- Preserve the requested SVG scale when preserveAspectRatio contains extra whitespace. Reimport affected SVG files and verify dimensions before machining.
- Reject Defpoints in any capitalization for shape and edit result IDs before DXF export. Choose another ID.
- Keep the existing 0.6.0 V4 gadget.

## 0.8.0-alpha
- Add design_cutting_board, design_vectors, drawing_recipe, edit_vectors and import_artwork. Export smooth SVG and layered DXF geometry separately from toolpath planning.
- Add a parametric pear outline and adjustable shoulder-crossing groove, transforms, fillets, offsets, boolean operations, lettering and six editable examples.
- Validate curve extents, closed loops, import units and revision boundaries. Keep the existing 0.6.0 V4 gadget.

## 0.7.1-alpha
- Find the public gadget and tool database when clients omit Windows environment variables. Verify installed files and report gadget status.
- Recover inventory locks on process exit and handle damaged update settings and queue diagnostics.
- Review exported outside-vector changes with sync_project and create a new revision. Existing machining schedules stay protected. The 0.6.0 gadget remains compatible.

## 0.7.0-alpha
- Add Shaker and raised panel schedules, drawer boxes, slide drilling, blind corners, sink bases, appliance bays, fillers, finished ends and toe skins.
- Add FaceFrame and Frameless presets, measured material profiles, saved hardware measurements and stock pricing. Include new parts in the assembly, nesting, labels and estimate.
- Add check_clearances, warnings in the layout and report, and a sample organic SVG outline. Validate new recipes in temporary storage before publishing projects.
- The VCarve gadget is unchanged from 0.6.0. Groove cutting, raised field profiling and exact hardware motion remain separate shop checks.

## 0.6.1-alpha
- Use the saved cutter for validation, profile previews, reliefs and nesting. Reject conflicting cutter requests.
- Reject closed face frames before creating projects. Account for the top dado fit when sizing inset doors. Accept tall pantry hinge positions in millimeters.
- Use per-pixel depth in the offline assembly preview and preserve the aspect ratio on resize.
- Back up only files the upgrade actually replaces. Check for edits before rollback and restore absent files to their original state.
- Uses the unchanged 0.6.0 gadget. The Windows installer is unsigned.

## 0.6.0-alpha
- Add multi-cabinet kitchen plans, elevation and assembly views, grain-aware shared sheets, QR labels, purchasing and costing reports and explicit inventory commits. Handle VCarve raw object identifiers. Use the matching 0.6 gadget. Native inch-based upper transfer, recovery and three-group toolpath preview checked on VCarve Pro 12.511.

## 0.5.0-alpha
- Add saved shop standards, editable assemblies, frame and door variants, stopped dados, mortises, integral tenons, boring templates and an offline 3D assembly guide.

## 0.4.1-alpha
- Roll back failed vector imports, refresh failed jobs and track separate drawings by imported ID. Add support reports and optional daily update checks.

## 0.4.0-alpha
- Add plan_toolpaths with a printable operation map and stage_toolpaths for reviewed, blind batches. Validate stock, full import membership, selected tools and per-group vector counts.
- Add wait_for_job, guarded undo_import, completed group counts, and paginated material and machine cutting presets.
- Requires the matching 0.4.0 gadget and a fresh import. Host tests use simulation. Native calculation and removal still require verification in disposable VCarve jobs.

## 0.3.1-alpha
- Require a fresh, matching blank inspection and verify live contours, IDs, layers, tool diameter and scheduled feature depths.
- Track the most recent imported sheet. Earlier or manually drawn vectors cannot be staged for machining.
- Keep request archives and add explicit crash recovery. Verify the enabled Codex entry and compare the installed binary to the packaged server. Requires the matching 0.3.1 gadget.

## 0.3.0-alpha
- Separate outside profiles, dados, rabbets, pin holes and hinge cups. True circles in DXF, polygonal hole markers in the gadget.
- Add base, upper, pantry and face frame generators, reliefs, grain-aware layout options, operation schedules and material estimates.
- Reject malformed rings, overlapping blanks, hidden SVG content and insufficient outside cutter clearance. Keep features with their parent through moves.
- Expire requests after ten minutes. Verify stock, datum, blank jobs and selected-object signatures. Experimental native blind pockets and drilling require local tool selection.
- Add diagnostics, per-user maintenance and regression tests. Requires the matching 0.3 gadget.
- Remaining work includes live VCarve validation, clean-machine testing, code signing, mixed grain optimization, slide drilling templates, more import formats, router-specific workholding and preview simulation.

## 0.2.0-alpha
Initial public release with 15 MCP tools, drawing exchange and partial depth profiles.
