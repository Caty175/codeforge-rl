# Architecture

The CLI in codeforge.py discovers directories under tasks/ and validates their contracts through task_config.py. The local validate command uses trusted fixtures. The run, oracle and benchmark commands enter the Harbor path.

1. runner.py creates a job directory and a Docker trial. Before the agent starts it checks network isolation and captures a Python file inventory and the configured module.
2. The oracle runs the supplied solution. For AI trials coding_agent.py sends instructions and tool results to a host-side model provider and executes shell calls in the container.
3. At agent completion the runner records a diff and resource counters. Only the configured module goes to grading.py. A separate clean environment prevents edits to the agent workspace from changing host assertions.
4. A completed summary becomes visible to reporting.py. The report command reads these summaries without rebuilding images or calling a model.

The host verdict in summary.json is authoritative. Harbor's result.json describes trial execution. An exception and a failed submission have different exit codes. See [verification](verification.md) for the test paths and [security](security.md) for trust boundaries.
