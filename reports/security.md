# Image scan results

## v0.1.2 security refresh

The [v0.1.1 scan](https://github.com/Caty175/codeforge-rl/actions/runs/49970785646) reported CVE-2026-38753 in BusyBox packages and CVE-2026-119586 in SQLite. All five Dockerfiles now apply Alpine repository updates during the build. The base digest stays fixed but OS package versions can change between uncached builds. Use the latest workflow artifacts to check the actual findings for each build.

## Rebuilt images

[Security run 49854275941](https://github.com/Caty175/codeforge-rl/actions/runs/49854275941) passed all seven jobs on commit 7686007. Each of CF-001 through CF-005 produced zero vulnerability findings in its Trivy report. Both Python dependency audits passed. Every image was built twice with matching application and package inventories.

The fix replaces the affected Debian packages with digest-pinned Alpine 3.25.1 bases, upgrades Python test dependencies and removes build tooling from the runtime. The scanner configuration, severity coverage and failure threshold are unchanged. This result applies to the images and vulnerability database used for that run. Rebuild from the updated checkout rather than reusing cached preview images.

## Original v0.1.0 preview

GitHub Actions [security run 49851463374](https://github.com/Caty175/codeforge-rl/actions/runs/49851463374) scanned the images for e76a5eb. Both Python environment audits passed. All five image scans failed. Counts include repeated package findings across targets. A listed fix may require a new base image or dependency lock.

| Task | Findings | High | Critical | With fixed version | Without fixed version |
|---|---:|---:|---:|---:|---:|
| cf-001 | 266 | 65 | 0 | 68 | 198 |
| cf-002 | 266 | 65 | 0 | 68 | 198 |
| cf-003 | 266 | 61 | 0 | 68 | 198 |
| cf-004 | 271 | 64 | 0 | 73 | 198 |
| cf-005 | 266 | 65 | 0 | 68 | 198 |

The original findings included libc, OpenSSL and Python packaging and test dependencies. The original tag still identifies the affected source.
