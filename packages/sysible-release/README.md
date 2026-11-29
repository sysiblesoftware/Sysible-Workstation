# sysible-release

Bootstraps apt for Sysible Workstation:

- `usr/share/keyrings/sysible-archive-keyring.gpg` — the Sysible repo signing key
  (fingerprint CFA4 B4E9 5EF5 44E0 6CEE D401 FBF0 856C D302 1431).
- `etc/apt/sources.list.d/sysible.sources` — the Sysible repo (only `sysible-*`).
- `etc/apt/sources.list.d/*.sources` — upstream vendor repos for the tools that
  are not in Debian or that we want newer than Debian (Docker CE, Kubernetes,
  Helm, HashiCorp, OpenTofu, VS Code, Google Cloud CLI).

The vendor **keyrings** are fetched by `usr/share/sysible/scripts/fetch-third-party-keyrings.sh`
during the ISO build (dpkg builds have no network). Until they're present, apt
simply skips those repos with a warning; the Sysible repo works regardless.

That script is the **only** place a third-party apt key is allowed to enter the
image, and it pins an expected OpenPGP fingerprint per vendor and **fails
closed**: an unpinned keyring, or one carrying a key that is not pinned, aborts
the build rather than installing it. A signing key is the trust anchor for a
whole repository — apt will install anything signed by it — so TLS to the key's
host is not treated as sufficient on its own. VSCodium's key is provisioned here
too, even though its apt source is written by the vendor hook rather than
shipped as a `.sources` file. Nothing else may dearmor a key into
`/usr/share/keyrings`; `tests/test_the_cloud_and_infra_tools_are_guaranteed.py`
enforces both halves of that.

When rebasing onto a new Debian release, update the codename in the vendor
`.sources` (e.g. `bookworm` → `trixie`) and the Kubernetes minor version.
