# Install CodeForge RL

Use Python 3.13 or 3.14, Git and Docker with Linux containers. On Windows, enable Docker Desktop's WSL2 integration and run the Linux commands inside your distribution. For native PowerShell, activate the environment with .venv/Scripts/Activate.ps1 instead of source.

```sh
git clone https://github.com/Caty175/codeforge-rl.git
cd codeforge-rl
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[runner]"
docker version
codeforge tasks list
codeforge validate cf-001
```

Check that Docker reports a server version and that the list contains cf-001 through cf-005. In the validation output, the reference and alternative should score 1. A starter score of 0 is expected.

Run `codeforge oracle cf-001` to exercise Harbor and the host grader. The first build needs registry and package access. If a build fails, try `codeforge build cf-001` to isolate the build from grading. Run from an editable checkout so that tasks and templates are available. Local reference trials need no API key.

Continue with [evaluation](evaluation.md).
