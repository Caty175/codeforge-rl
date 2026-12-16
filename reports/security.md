# Image scan results

GitHub Actions [security run 49851463374](https://github.com/Caty175/codeforge-rl/actions/runs/49851463374) scanned the images for e76a5eb. Both Python environment audits passed. All five image scans failed. Counts include repeated package findings across targets. A listed fix may require a new base image or dependency lock.

| Task | Findings | High | Critical | With fixed version | Without fixed version |
|---|---:|---:|---:|---:|---:|
| cf-001 | 266 | 65 | 0 | 68 | 198 |
| cf-002 | 266 | 65 | 0 | 68 | 198 |
| cf-003 | 266 | 61 | 0 | 68 | 198 |
| cf-004 | 271 | 64 | 0 | 73 | 198 |
| cf-005 | 266 | 65 | 0 | 68 | 198 |

Prioritize base system updates for libc and OpenSSL, then review Python packaging and test dependencies. See the individual image artifacts on the linked run for package versions. This preview has no security clearance.
