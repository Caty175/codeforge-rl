# Author a challenge

Start in a clean checkout and choose an unused lowercase ID.

```sh
codeforge tasks create cf-006
codeforge tasks info cf-006
codeforge validate cf-006
```

Edit task.toml and instruction.md together. Specify the public interface, edge cases, prohibited changes and measurable limits. The module path is relative to /app. Record upstream source, commit, license and attribution for a repository task. Keep setup dependencies pinned and the build context limited to environment/.

Put the defective implementation in the image. Keep the repair in solution/solve.sh and verification in tests/test.sh. Include at least one independent correct variation, an empty submission, regressions and plausible incomplete answers. A fixture substitution must match its intended source exactly once.

For a new contract, register a host grader in grading.py before running an agent. Add acceptance cases in check_submissions.py and the task ID to the image matrix in security.yml. Check that the clean image can exercise the target with no solution or verifier directory mounted. Run the [verification checklist](verification.md) before publishing.
