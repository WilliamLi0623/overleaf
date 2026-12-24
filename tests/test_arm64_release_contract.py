from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/release-arm64.yml"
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
    assert "UPSTREAM_REF: main" in text
    assert "pull_request" not in text


def test_dispatch_sha_is_passed_as_env_and_validated_before_use():
    text = WORKFLOW.read_text()
    assert "REQUESTED_UPSTREAM_SHA: ${{ inputs.upstream_sha }}" in text
    assert "sha='${{ inputs.upstream_sha }}'" not in text
    assert '[[ "$REQUESTED_UPSTREAM_SHA" =~ ^[0-9a-fA-F]{40}$ ]]' in text
    assert 'sha="${REQUESTED_UPSTREAM_SHA,,}"' in text


def test_smoke_dependencies_start_before_app_and_cleanup_removes_network():
    text = WORKFLOW.read_text()
    mongo_start = text.index("docker run -d --name mongo")
    redis_start = text.index("docker run -d --name redis")
    app_start = text.index("docker run -d --name overleaf-smoke")
    assert mongo_start < app_start
    assert redis_start < app_start
    assert "Start dependencies and wait for readiness" in text
    assert "docker exec mongo mongosh" in text
    assert "docker exec redis redis-cli ping" in text
    assert "docker network rm overleaf-smoke" in text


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


def test_sbom_scans_exact_pulled_registry_tag_with_docker_source():
    text = WORKFLOW.read_text()
    assert 'docker pull --platform linux/arm64 "${IMAGE_CE}:${RELEASE_TAG}"' in text
    assert '"docker:${IMAGE_CE}:${RELEASE_TAG}"' in text
    assert '"oci:${IMAGE_CE}:${RELEASE_TAG}"' not in text
    assert '"docker:${IMAGE_CE}"' not in text
    assert "/var/run/docker.sock:/var/run/docker.sock" in text


def test_release_docs_state_setup_and_license_obligations():
    workflow = WORKFLOW.read_text()
    docs = DOC.read_text().lower()
    checklist = CHECKLIST.read_text().lower()
    for needle in ("runner", "arm64", "permissions", "no untrusted", "immutable"):
        assert needle in docs
    for needle in ("agpl", "trademark", "source offer", "unofficial fork", "sbom"):
        assert needle in checklist
    assert 'release_version="${version#v}"' in workflow
    assert 'release_version: ${{ steps.resolve.outputs.release_version }}' in workflow
    assert 'RELEASE_VERSION: ${{ needs.discover.outputs.release_version }}' in workflow
    assert "RELEASE_TAG: v${{ needs.discover.outputs.release_version }}-arm64" in workflow
    assert "v${{ needs.discover.outputs.version }}-arm64" not in workflow
