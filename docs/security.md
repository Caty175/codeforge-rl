# Security and release checks

Use disposable, isolated workers for model-generated code. The original v0.1.0 images have outstanding findings. Update the checkout and run `codeforge build all` to build the replacements. Review the [scan summary](../reports/security.md) before deployment.

The task images use digest-pinned Alpine Python bases. Bash remains available for Harbor. Install dependencies in the image build before the package installer is removed. Runtime containers remain offline and run as user 10001. Recheck the Alpine package version pins when updating the base digest.

The host holds provider credentials. Only use trusted task definitions. Treat shell output and task content as potentially sensitive because the model receives them. Keep jobs/, environment files and raw traces private. Inspect exported reports before sharing.

Use codeforge score or the CodeForge runner for submissions. Direct Harbor verification, smoke.ps1 and local validation can mount trusted files or run local code. Public tests are visible to anyone with the checkout. A separate host verdict cannot prove a submission behaves correctly on every unseen input.

The security workflow audits dependencies and scans both OS and application packages. Download the image artifact for a failed job and inspect scan.json. Review fixed versions, update pinned sources and lock files, rebuild twice, repeat regression checks and rerun scanning. Track unresolved upstream findings separately. A failed scan blocks a clean release claim.
