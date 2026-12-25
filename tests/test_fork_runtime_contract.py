import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
INIT_JS = ROOT / "bin/shared/mongodb-init-replica-set.js"
COMPOSE = ROOT / "docker-compose.yml"
WORKFLOWS = [
    ROOT / ".github/workflows/release-arm64.yml",
    ROOT / ".github/workflows/nightly-arm64.yml",
]

# Runs the initdb script inside a vm with stubbed mongosh globals. A fake clock
# is driven by sleep() so the primary-wait loop finishes instantly.
HARNESS = r"""
const vm = require('node:vm');
const fs = require('node:fs');
const [file, scenario] = process.argv.slice(1);
const code = fs.readFileSync(file, 'utf8');
let clock = 0;
const calls = { initiate: [], hello: 0, sleep: 0 };
const state = {
  initiated: scenario === 'already-initiated',
  primaryAfter: scenario === 'never-primary' ? Infinity : 3,
};
const rs = {
  status() {
    if (!state.initiated) throw new Error('no replset config has been initiated');
    return { ok: 1, set: 'overleaf' };
  },
  initiate(cfg) {
    calls.initiate.push(cfg);
    state.initiated = true;
    return { ok: 1 };
  },
};
const db = {
  hello() {
    calls.hello += 1;
    return { isWritablePrimary: calls.hello >= state.primaryAfter };
  },
};
const sandbox = {
  rs,
  db,
  print() {},
  console,
  sleep(ms) { calls.sleep += 1; clock += ms; },
  Date: { now: () => clock },
};
let error = null;
try {
  vm.runInNewContext(code, sandbox, { filename: file });
} catch (e) {
  error = String((e && e.message) || e);
}
process.stdout.write(JSON.stringify({
  initiateCalls: calls.initiate,
  primaryWaits: calls.sleep,
  error,
}));
"""


def run_initdb_script(scenario):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is required to exercise the mongo initdb script")
    result = subprocess.run(
        [node, "-e", HARNESS, str(INIT_JS), scenario],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def test_initdb_fresh_volume_initiates_replica_set_and_waits_for_primary():
    outcome = run_initdb_script("fresh")
    assert outcome["error"] is None
    assert len(outcome["initiateCalls"]) == 1
    cfg = outcome["initiateCalls"][0]
    assert cfg["_id"] == "overleaf"
    assert cfg["members"] == [{"_id": 0, "host": "mongo:27017"}]
    # The app races the election unless the script blocks until a primary exists.
    assert outcome["primaryWaits"] > 0


def test_initdb_is_idempotent_when_replica_set_already_initiated():
    outcome = run_initdb_script("already-initiated")
    assert outcome["error"] is None
    assert outcome["initiateCalls"] == []


def test_initdb_fails_clearly_when_no_primary_is_elected():
    outcome = run_initdb_script("never-primary")
    assert outcome["error"] is not None
    assert "primary" in outcome["error"].lower()


def test_mongo_healthcheck_requires_writable_primary_not_just_reachability():
    text = COMPOSE.read_text()
    match = re.search(r"^  mongo:\n(.*?)^  redis:", text, re.MULTILINE | re.DOTALL)
    assert match, "mongo service block not found in docker-compose.yml"
    block = match.group(1)
    assert "isWritablePrimary" in block
    assert "db.stats().ok" not in block


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_smoke_login_check_requires_exact_200_and_rejects_redirects(workflow):
    text = workflow.read_text()
    # An Access/SSO redirect is a 3xx. curl --fail and bare exit codes accept
    # it, so the contract is the exact status code of the login page.
    assert "--write-out '%{http_code}'" in text
    assert '== "200"' in text
    assert "curl --fail --silent --show-error http://127.0.0.1:18080/login" not in text


def _tracked_modes():
    if not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    result = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-s", "-z"],
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("git ls-files unavailable")
    entries = []
    for record in result.stdout.split(b"\0"):
        if not record:
            continue
        meta, _, path = record.partition(b"\t")
        mode = meta.split(b" ", 1)[0].decode()
        entries.append((mode, path.decode("utf-8", "surrogateescape")))
    return entries


SHELL_SHEBANG = re.compile(rb"^#!\s*(/bin/|/usr/bin/env\s+)(ba|da|z|k)?sh\b")


def test_tracked_shell_scripts_are_executable():
    # Only shell shebangs are checked. Node entry points with a node shebang
    # are run as `node <path>` and do not need the executable bit.
    offenders = []
    for mode, path in _tracked_modes():
        if mode != "100644":
            continue
        with open(ROOT / path, "rb") as handle:
            first_line = handle.readline(256)
        if SHELL_SHEBANG.match(first_line):
            offenders.append(path)
    assert offenders == [], f"shell scripts missing executable bit: {offenders}"


@pytest.mark.parametrize(
    "path",
    [
        "services/clsi/bin/acceptance_test",
        "services/history-v1/storage/scripts/persist_and_expire_queues.sh",
        "services/history-v1/storage/scripts/retry_failed_backups.sh",
    ],
)
def test_known_shebang_scripts_are_tracked_executable(path):
    modes = dict((p, m) for m, p in _tracked_modes())
    assert modes[path] == "100755"
