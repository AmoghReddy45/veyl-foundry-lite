# Secondary control for equal-valued replacements

Added during collection after the first 18 sessions finished and before opening diffs or computing eligibility. This does not change the primary tests, criteria or choice of default.

The main audit checks functional consequences. It can miss two distinct components containing identical values. On a fresh target keep the original handle, replace it with a different one with equal projected values and commit. Undo. After undo, try an edit that mutates the live handle, replaces it and aborts. Then redo the original replacement. Check successful traversal, distinct initial handles, equality of both value projections and exact identity at all three restoration points. The requests explicitly require restoring the handle for the corresponding version.

Two controls run per repository before scoring. The operational reference must meet all expectations. A deliberately faulty control restores state and then replaces the live component with a new one with the same projected value after each restoration. Both value reads should pass and each identity check should fail. This tests the sensitivity of these particular observations on a known constructed fault. It does not establish overall agent quality or determine human acceptance. Publish all candidate outcomes separately.
