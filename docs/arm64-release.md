# Unofficial ARM64 releases

This fork publishes an automated, hourly ARM64 build of the upstream Overleaf Community Edition source. The workflow is `.github/workflows/upstream-sync-arm64-release.yml`.

## Runner and trust boundary

Builds run only on GitHub's documented public ARM64 hosted runner label, `ubuntu-24.04-arm`. The job verifies `RUNNER_ARCH=ARM64` and the CPU architecture before doing any build work. If GitHub cannot provision that label, or the runner is not ARM64, the job fails clearly. It does not silently use a self-hosted runner, QEMU emulation, or another architecture.

The scheduled workflow resolves an exact upstream commit SHA, then checks out that SHA rather than a moving tree. Release jobs run only when the workflow is executing on the repository's current default branch. A manual dispatch can name an exact 40-character SHA, but it still must run from the trusted default branch. Pull requests are intentionally not release triggers, and no untrusted branch is allowed to publish a release.

## Outputs and immutability

Images are published only under this fork's GHCR namespace:

- `ghcr.io/<fork-owner>/overleaf-arm64-fork-base:v<upstream-version>-arm64`
- `ghcr.io/<fork-owner>/overleaf-arm64-fork:v<upstream-version>-arm64`

The workflow never publishes official Overleaf or `sharelatex` coordinates. The release tag is derived from the exact upstream version and ARM64 suffix. Tags and releases are immutable: existing GitHub releases are detected and cause failure; the workflow never clobbers or replaces an existing release.

Each release includes a source archive, SPDX SBOM, license copy, unofficial-fork/trademark notice, and SHA-256 manifest. Smoke tests exercise `/login`, nginx and Node processes, MongoDB `mongosh`, and Redis `redis-cli` before release publication.

## Repository setup

1. Enable GitHub Actions for the fork.
2. Ensure Actions can write repository contents and packages, or adjust the repository's workflow-token policy and permissions to permit the job's declared `contents: write` and `packages: write` permissions.
3. Keep the default branch protected. The workflow's branch gate is a second defense, not a replacement for branch protection.
4. Confirm the fork's owner can publish to its own GHCR namespace.

The first scheduled run is the availability check for GitHub-hosted ARM64. If the public ARM64 label is unavailable for the repository or plan, the run must remain failed until GitHub-hosted ARM64 is available; do not add a self-hosted or QEMU fallback.
