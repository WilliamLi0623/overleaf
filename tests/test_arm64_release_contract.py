import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/release-arm64.yml"
BASE_DOCKERFILE = ROOT / "server-ce/Dockerfile-base"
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
    assert "UPSTREAM_REPOSITORY: overleaf/overleaf" in text
    assert "pull_request" not in text


def test_workflow_discovers_latest_official_lightweight_or_annotated_release_tag():
    text = WORKFLOW.read_text()
    assert "latest upstream official release tag" in text
    assert "git ls-remote --tags" in text
    assert "sort -V | tail -n 1" in text
    assert "refs/tags/$tag^{}" in text
    assert "refs/tags/$tag" in text
    assert 'release_version="${tag#v}"' in text
    assert "UPSTREAM_TAG" in text
    assert "ref: ${{ env.UPSTREAM_TAG }}" in text
    assert "Verify checked out tag commit" in text


def test_smoke_dependencies_start_before_app_and_cleanup_removes_network():
    text = WORKFLOW.read_text()
    mongo_start = text.index("docker run -d --name mongo")
    redis_start = text.index("docker run -d --name redis")
    app_start = text.index("docker run -d --name overleaf-smoke")
    assert mongo_start < app_start
    assert redis_start < app_start
    assert "Start dependencies and smoke test them before the app" in text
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
        "licenses",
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


def test_base_image_preinstalls_latex_packages_used_by_common_documents():
    base = BASE_DOCKERFILE.read_text()
    # silence.sty ships in the CTAN "silence" package, which the scheme-basic
    # TeX Live install does not include. Without it, documents that load
    # \usepackage{silence} fail with "File `silence.sty' not found".
    tlmgr_block = base[base.index("tlmgr install"):base.index("tlmgr path add")]
    installed = set(re.findall(r"^\s+([A-Za-z0-9_-]+)\s*\\?$", tlmgr_block, re.MULTILINE))
    assert {"latexmk", "silence"} <= installed


def test_workflow_compile_smoke_test_uses_silence_package():
    text = WORKFLOW.read_text()
    assert "Compile smoke test" in text
    assert "kpsewhich silence.sty" in text
    assert "\\usepackage{silence}" in text
    assert "pdflatex" in text
    assert "-halt-on-error" in text


def test_release_docs_state_setup_and_license_obligations():
    workflow = WORKFLOW.read_text()
    docs = DOC.read_text().lower()
    checklist = CHECKLIST.read_text().lower()
    for needle in ("runner", "arm64", "permissions", "no untrusted", "immutable"):
        assert needle in docs
    for needle in ("agpl", "trademark", "source offer", "unofficial fork", "sbom"):
        assert needle in checklist
    assert 'release_version="${tag#v}"' in workflow
    assert 'release_version: ${{ steps.resolve.outputs.release_version }}' in workflow
    assert 'RELEASE_VERSION: ${{ needs.discover.outputs.release_version }}' in workflow
    assert "RELEASE_TAG: v${{ needs.discover.outputs.release_version }}-arm64" in workflow
    assert "v${{ needs.discover.outputs.version }}-arm64" not in workflow


def test_ghcr_image_coordinates_are_strictly_lowercase():
    nightly = (ROOT / ".github/workflows/nightly-arm64.yml").read_text()
    release = WORKFLOW.read_text()
    for name, text in (("nightly-arm64.yml", nightly), ("release-arm64.yml", release)):
        assert "ghcr.io/${{ github.repository_owner }}" not in text, name
        coords = re.findall(r"ghcr\.io/[^\s'\"]+", text)
        assert coords, f"no ghcr.io coordinates found in {name}"
        for coord in coords:
            assert coord == coord.lower(), f"non-lowercase GHCR coordinate in {name}: {coord}"


def test_nightly_workflow_skips_already_published_upstream_sha_unless_forced():
    nightly = (ROOT / ".github/workflows/nightly-arm64.yml").read_text()
    assert "should_build" in nightly
    assert "if: needs.discover.outputs.should_build == 'true'" in nightly
    assert "FORCE_BUILD" in nightly
    assert "inputs.force" in nightly


def test_release_workflow_checks_eligibility_before_arm64_build():
    release = WORKFLOW.read_text()
    assert "Check release eligibility" in release
    assert "needs.discover.outputs.should_build == 'true'" in release
    assert "server-ce/Dockerfile-base" in release

