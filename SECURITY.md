# Security and responsible testing

Only open trusted projects. The local MCP server writes to your user profile. The gadget reads local queue files under your Windows account. Anyone able to modify those files can alter requests. The selection signature detects accidental changes, not hostile edits or all internal geometry changes. The gadget does not run arbitrary scripts from the queue.

Use disposable jobs for tests. Verify the actual material, measurements, toolpaths, tool database, fixtures and simulation in VCarve before cutting. Keep the machine disconnected during software tests.

Report sensitive problems privately to the maintainer via GitHub private vulnerability reporting if available. Otherwise request a private channel without posting exploit details or customer data. Include the version, impact and a sanitized example.
