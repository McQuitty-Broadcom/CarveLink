# Changes

## 0.3.0-alpha
- Separate outside profiles, dados, rabbets, pin holes and hinge cups. True circles in DXF, polygonal hole markers in the gadget.
- Add base, upper, pantry and face frame generators, reliefs, grain-aware layout options, operation schedules and material estimates.
- Reject malformed rings, overlapping blanks, hidden SVG content and insufficient outside cutter clearance. Keep features with their parent through moves.
- Expire requests after ten minutes. Verify stock, datum, blank jobs and selected-object signatures. Experimental native blind pockets and drilling require local tool selection.
- Add diagnostics, per-user maintenance and regression tests. Requires the matching 0.3 gadget.
- Remaining work includes live VCarve validation, clean-machine testing, code signing, mixed grain optimization, slide drilling templates, more import formats, router-specific workholding and preview simulation.

## 0.2.0-alpha
Initial public release with 15 MCP tools, drawing exchange and partial depth profiles.
