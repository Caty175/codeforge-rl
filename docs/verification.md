# Verify a change

Run the fast checks in the checkout with the runner extra installed.

```sh
python -m pip install coverage
python -m coverage run -m unittest test_config test_commands test_framework test_reporting
python -m coverage report
```

The minimum aggregate statement coverage is 85%. Coverage measures the framework. Docker tests separately exercise task behavior.

```sh
codeforge validate all
codeforge build all
python check_submissions.py
python check_builds.py cf-001
python -m unittest test_runner
```

Validation compares fixture rewards against expectations. The submission matrix exercises clean host grading. Inspect qa-results/matrix.json for discrepancies. The build check compares application file hashes, Python versions and package inventories across two builds. It does not guarantee byte-identical images.

The scripted runner test uses simulated replies with real Docker trials. Keep these results separate from live model measurements. When debugging an error, inspect the job's events.jsonl and trial.log before assigning a solution failure.
