"""`jobsearch-core`'s package (jobsearch 0.103.0; docs/design-jobsearch-harness-neutral.md section 3, B1; dev 1237).

`jobsearch_core.py` is the entry point: a stdlib MCP server over stdio. This package holds what it does, one capability per module (design-component-segmentation.md):

  protocol    JSON-RPC over stdio: `initialize` answered at once, `tools/list`, `tools/call`, one write lock
  server      the two tools, the start-up thread, and the floor line owed to every tool result
  jobs        the start-up jobs in their order, each one's outcome recorded as it ends
  outcomes    `core_status.json`: written atomically, read back by `status` and by the SessionStart `--notices` entry
  stamp       the version stamp: a profile last opened by a newer engine is never written to
  floor       the Claude Code floor (W-floor), read from `initialize`'s `clientInfo`
  machine     reads of the machine: Node, gmail-multi, the Windows host rows, jobsearch-browser's status file
  procs       one child process per engine script: argv, no shell, no inherited stdin, a deadline
  run_enum    GENERATED: the scripts the agent bodies call (`enum_gen.py` writes and checks it)
  enum_gen    the generator
"""
