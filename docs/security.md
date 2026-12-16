# Security and release checks

Use disposable, isolated workers for model-generated code. The release images have outstanding scanner findings. Restrict the preview to trusted local development. Review the [scan summary](../reports/security.md) before deployment.

The host holds provider credentials. Only use trusted task definitions. Treat shell output and task content as potentially sensitive because the model receives them. Keep jobs/, environment files and raw traces private. Inspect exported reports before sharing.

Use codeforge score or the CodeForge runner for submissions. Direct Harbor verification, smoke.ps1 and local validation can mount trusted files or run local code. Public tests are visible to anyone with the checkout. A separate host verdict cannot prove a submission behaves correctly on every unseen input.

The security workflow audits dependencies and scans both OS and application packages. Download the image artifact for a failed job and inspect scan.json. Review fixed versions, update pinned sources and lock files, rebuild twice, repeat regression checks and rerun scanning. Track unresolved upstream findings separately. A failed scan blocks a clean release claim.
