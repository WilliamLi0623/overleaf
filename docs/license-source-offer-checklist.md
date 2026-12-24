# ARM64 release license and source-offer checklist

Before enabling distribution of an unofficial fork release, verify:

- The Overleaf Community Edition AGPL-3.0 license is retained in the repository and attached to every release.
- The release includes the exact source archive for the upstream SHA used to build the images, or a durable written source offer covering the corresponding source.
- The SPDX SBOM is attached and identifies the build output and dependency inventory.
- Third-party license and notice files remain available; review the SBOM and source tree for additional notices before each policy change.
- The release notes identify the build as an unofficial fork and do not imply Overleaf endorsement or official support.
- Overleaf names, logos, and other trademarks are not used to suggest official Docker coordinates or official distribution. The workflow publishes only fork-owned GHCR coordinates.
- Existing release tags are immutable: never replace an existing tag or release asset. Create a new release for a new exact upstream SHA.
- The source archive, license, notice, SBOM, and checksum manifest are retained together with the release.
