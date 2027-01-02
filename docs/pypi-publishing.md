# PyPI publishing readiness

This is a build-and-review pipeline only. It does not register a package, publish to TestPyPI or PyPI, create a release, or request an OIDC token. GitHub Actions artifacts are temporary review evidence, not registry releases.

## Coordinated version and registry gates

- The existing GitHub Releases v0.1.0 artifacts and their checksums remain historical and unchanged. Candidate 0.1.1 is a new distribution version, not a published release.
- Core and Bring use the same version; Bring pins core exactly, and MCP pins Bring with its MCP extra exactly. Other repository labs track the new core pin for checkout CI only; their distributions and the optional native package are outside this publication plan.
- Public PyPI and TestPyPI JSON lookups returned HTTP 404 for all three intended names on 2026-12-28. The official MCP Registry search for `io.github.arielsmoliar/winnilab` returned no entries. These are availability signals, not ownership claims or guarantees of registrability. Recheck immediately before publication and verify the authenticated maintainer and Trusted Publisher configuration; do not reserve names or initiate uploads without approval.
- The MCP namespace matches the GitHub repository owner. Actual namespace authorization must be verified in the approved publishing process.

## Review a candidate

1. Run the PyPI candidate workflow on a reviewed PR. It builds twice with the existing pinned toolchain, compares checksums, runs the existing offline installed-wheel tests, and runs strict Twine metadata checks for core and Bring wheels and source archives.
2. Review the wheel, source distribution, SHA256SUMS and package description. The coordinated candidate is 0.1.1 for winnilab, winnilab-bring and winnilab-mcp; the latter is prepared in a separate dependent PR. All remain unauthorized for distribution.
3. Before any public upload, check ownership and availability of the intended package name and select a fresh version if the current release's artifacts differ. Do not overwrite or reuse an immutable release version; update version-dependent build/check constants, dependent pins and release documentation together.
4. Obtain explicit maintainer approval for a separate TestPyPI release workflow and publishing environment. Configure a dedicated Trusted Publisher only after confirming the namespace, repository and workflow identity.
5. Build from the reviewed release commit, validate artifacts and attestations, require an environment reviewer where supported, and install the exact TestPyPI artifact in a clean environment. Obtain separate approval before production PyPI publication.

Keep the future release workflow separate from PR validation: only the publishing job should receive OIDC permission. It should retrieve prevalidated artifacts rather than build untrusted PR code. Do not activate any publication trigger in this PR.

References: [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/), [security considerations](https://docs.pypi.org/trusted-publishers/security-model/).
