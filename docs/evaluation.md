# Evaluate agents and interpret results

Run an offline baseline first. Copy the printed benchmark ID into the report commands.

```sh
codeforge benchmark --all --agent oracle
codeforge report --benchmark ID --format markdown --output evaluation.md
codeforge report --benchmark ID --format csv --output runs.csv
codeforge report --benchmark ID --format csv --summary --output groups.csv
```

To measure an AI agent, set OPENAI_API_KEY or ANTHROPIC_API_KEY in the host environment. Replace MODEL_ID with a supported bare model ID. Each attempt can incur charges.

```sh
codeforge benchmark cf-001 --agent openai --model MODEL_ID --attempts 3
codeforge report --benchmark ID --k 3 --format json
```

Use equal task sets, versions, attempt counts and budgets for comparisons. Success rate counts graded trials. Pass@k averages the chance of drawing at least one passing submission across eligible task, agent and model groups. With one trial per task only Pass@1 is available. Errors and missing measurements should be reviewed separately.

CPU measurements cover the container agent phase. Peak memory includes setup. Billing figures use available model prices. Review priced_runs before adding costs. See the [reference report](../reports/96527da9751d/benchmark.md) for an earlier oracle baseline.
