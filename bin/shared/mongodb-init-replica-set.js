/* eslint-disable no-undef */

// Runs once from docker-entrypoint-initdb.d on an empty data volume.
// Initiation is skipped when the set already exists, and the script blocks
// until this node is primary so the app does not start mid-election.

const replSetId = 'overleaf'
const memberHost = 'mongo:27017'
const primaryTimeoutMs = 60000

function replicaSetInitiated() {
  try {
    rs.status()
    return true
  } catch (err) {
    return false
  }
}

if (!replicaSetInitiated()) {
  const res = rs.initiate({
    _id: replSetId,
    members: [{ _id: 0, host: memberHost }],
  })
  if (!res || res.ok !== 1) {
    throw new Error('rs.initiate failed: ' + JSON.stringify(res))
  }
}

const deadline = Date.now() + primaryTimeoutMs
while (!db.hello().isWritablePrimary) {
  if (Date.now() > deadline) {
    throw new Error(
      'replica set ' + replSetId + ' did not elect a primary within ' +
        primaryTimeoutMs + 'ms; check --replSet and the member host ' + memberHost
    )
  }
  sleep(500)
}
print('replica set ' + replSetId + ' is ready')
