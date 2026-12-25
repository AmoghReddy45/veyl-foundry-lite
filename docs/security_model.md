# Execution and evidence boundaries

Use only trusted local tasks, code, commands and run bundles. The runner executes shell commands and Python on your machine as your user. It is a teaching and reproduction tool. It does not sandbox code, conceal fixtures, prevent access to the host filesystem or block network access. The example Dockerfile is illustrative.

- The runner copies the task, creates a separate submission workspace, supplies a temporary home and passes a small environment including the host PATH. The repair command does not receive the task root variable. The grader runs separately. A process can still discover nearby files. Never treat these results as a blind evaluation of an untrusted agent.
- Each process has a wall-clock timeout (60 seconds by default for a command or checker, five seconds per billing invocation). The runner rejects process streams over 1 MB at completion. There is no hard disk or memory quota. Candidate billing files over 64 KiB each are out of scope.
- Use a fresh output directory. Existing run paths are refused. Successful and rejected grades keep a copy of the task and candidate plus an unsigned SHA-256 file manifest. The runtime is local. This detects accidental changes, and cannot authenticate a bundle from another party. Inspect the contents before regrading or sharing. Logs can include commands, paths and terminal output.
- The Moov study executes pinned upstream Go tests separately. Some bind loopback sockets. Offline mode requires a Git checkout with the pinned object and cached dependencies. It disables module downloads. It does not enforce network isolation.

The historical export appears in [the manifest](../PUBLIC_EXPORT_MANIFEST.json). Public diagnostics are self-contained. Private tasks, graders, provider logs and customer material stay outside this package. Managed deployment controls are described separately on the [security page](https://veyl.work/security).
