# Evaluation evidence for v0.1.0

The [local QA snapshot](qa.json) records 40 of 40 expected submission outcomes across five tasks, 86.28% framework statement coverage and successful scripted OpenAI and Anthropic trials. Scripted responses exercise the integrations. They do not measure model ability.

The earlier [oracle benchmark](96527da9751d/benchmark.md) recorded five reference passes in 252.682 seconds total. It predates the current host-side grading path. One sample per task supports Pass@1 only. The [per-run CSV](96527da9751d/runs.csv), [group CSV](96527da9751d/summary.csv) and [JSON](96527da9751d/benchmark.json) retain the original measurements.

The [image scan report](security.md) compares the original preview and rebuilt images. Review the [workflows](https://github.com/Caty175/codeforge-rl/actions) for remote checks. To reproduce a baseline on the current revision, follow the [evaluation guide](../docs/evaluation.md).
