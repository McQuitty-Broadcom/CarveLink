# Contributing

Use Python 3.12 on Windows. Run the README build sequence in a clean checkout. Include a regression test, sample dimensions and expected result with changes to geometry.

For bug reports include the exact CarveLink and VCarve versions, units, input, expected and observed behavior and sanitized diagnostics. Omit personal paths and licensed files. For feature requests describe the shop task, sample dimensions and desired output.

Before publishing, run pytest and the packaged integration suite. Review the source allowlist and third-party notices. Verify SHA256SUMS.txt. Test install, upgrade and removal on a clean machine before claiming production support. For live host tests check a disposable metric and inch job, wrong datum, nonempty job, altered selection and expired requests. Inspect each operation in preview without running a machine.

For 0.4 use an upper case with 76 pins, four dados and six optional outside profiles. In both inch and metric jobs verify the preview against the operation schedule. Test cancelling the second tool, a modified or extra vector, a changed thickness, a pre-existing toolpath and a geometry-only undo. Confirm that a partial failure reports the completed groups. Never test with a production drawing.
