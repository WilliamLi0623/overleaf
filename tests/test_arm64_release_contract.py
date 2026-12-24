from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/upstream-sync-arm64-release.yml"
DOC = ROOT / "docs/arm64-release.md"
CHECKLIST = ROOT / "docs/license-source-offer-checklist.md"


def test_workflow_has_hourly_trusted_sync_and_arm64_release():
    text = WORKFLOW.read_text()
    assert "cron: \"17 * * * *\"" in text
    assert "upstream" in text
    assert "runs-on: ubuntu-24.04-arm" in text
    assert "RUNNER_ARCH" in text and "ARM64" in text
    assert "self-hosted" in text  # the failure message must reject this fallback
    assert "QEMU" in text  # the failure message must reject emulation
    assert "contents: write" in text
    assert "packages: write" in text
    assert "workflow_dispatch" in text
    assert "pull_request" not in text


def test_workflow_builds_source_derived_images_and_never_uses_official_coordinates():
    text = WORKFLOW.read_text()
    assert "server-ce/Dockerfile-base" in text
    assert "server-ce/Dockerfile" in text
    assert "linux/arm64" in text
    assert "ghcr.io/" in text
    assert "sharelatex/sharelatex" not in text
    assert "docker.io/overleaf" not in text


def test_workflow_records_sha_runs_smoke_checks_and_publishes_evidence():
    text = WORKFLOW.read_text()
    for needle in (
        "UPSTREAM_SHA",
        "sha256sum",
        "syft",
        "source.tar.gz",
        "license",
        "trademark",
        "unofficial fork",
        "/login",
        "mongosh",
        "redis-cli",
        "gh release create",
    ):
        assert needle.lower() in text.lower()
    assert "--clobber" not in text


def test_release_docs_state_setup_and_license_obligations():
    workflow = WORKFLOW.read_text()
    docs = DOC.read_text().lower()
    checklist = CHECKLIST.read_text().lower()
    for needle in ("runner", "arm64", "permissions", "no untrusted", "immutable"):
        assert needle in docs
    for needle in ("agpl", "trademark", "source offer", "unofficial fork", "sbom"):
        assert needle in checklist
    assert "v${{ needs.discover.outputs.version }}-arm64" in workflow
