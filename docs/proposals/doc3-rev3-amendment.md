# Document 3 — Security and Compatibility Audit: Revision 3 amendment (proposed)

17 December 2026 · Status: **PROPOSED, not approved by the creator.**
This text amends only the affected sections of Document 3 Revision 2 (16 Dec 2026). Revision 2
and its change log Δ3.01–Δ3.10 stay as they are. Labels: **[C]** requested by the creator,
**[A]** recommended by the assistant, needs approval.

Requested by the creator on 17 Dec 2026 [C]: (A) establish how the security scanners
themselves are verified before they are trusted; (B) give each dependency without a published
signature an approved method for checksum provenance, resolved before milestone 5.1
(admission) is complete.

## What was checked live on 17 Dec 2026, and what was not

Checked from this session (read-only git metadata, nothing downloaded beyond tag and commit
objects, nothing executed):

| Project | Latest release tag found | Tag object | Tag signature | Commit signature |
|---|---|---|---|---|
| OSV-Scanner | v2.8.0 | lightweight | none | GitHub web-flow key only |
| Syft | v1.58.0 (Doc 3 pins v1.57.2) | annotated | none | GitHub web-flow key only |
| Grype | v0.124.0 (Doc 3 pins v0.122.1) | annotated | none | GitHub web-flow key only |
| Trivy | v0.77.0 | lightweight | none | GitHub web-flow key only |
| Gitleaks | v8.30.1 | lightweight | none | none |
| Semgrep | v1.189.0 | annotated | none | none |
| cosign | v3.1.6 | annotated | **SSH signature** | — |
| NATS server | v2.15.4 | annotated | **PGP signature, key id 8993BAD6C5E51CD8** | — |
| gVisor | release-20261214.0 | annotated | none | GitHub web-flow key only |
| OpenBao | v2.7.3 (release tags exist on GitHub) | lightweight | none | GitHub web-flow key only |

"GitHub web-flow key" (key id B5690EEEBB952194) only shows that the commit was made through
GitHub's interface. It does not identify the publisher and is **not** accepted as provenance.

**Not checked, stated plainly:** release assets (signatures, certificates, checksum files, SLSA
provenance) could not be listed: GitHub release pages and the GitHub API for these projects are
blocked from this session. Which projects publish cosign signatures or provenance for their
binaries, and under which certificate identity, is therefore **unverified** and must be confirmed
at the start of milestone 5.1. OSV was not re-queried for the newer Syft, Grype and OSV-Scanner
releases. Δ3.11

Two corrections to Revision 2 follow from the table: NATS release tags are PGP-signed (the
"unsigned" finding applies to its binaries, per Scorecard, not to its source tags), and OpenBao
has release tags on GitHub even though the Go module proxy shows only pseudo-versions. Δ3.12

## A. Bootstrapping trust in the scanners [A] Δ3.13

The admission gate (steps 3–8) relies on OSV-Scanner, Syft, Grype, Gitleaks, Semgrep and
cosign. They cannot vet themselves, so they pass a separate bootstrap before first use, inside
the milestone 5.1 disposable VM.

**Trust anchors (fixed in writing before 5.1, each fingerprint confirmed from two independent
sources):**
1. The Linux distribution's signed installer image and signed package repository (base OS, git,
   GnuPG).
2. The Go toolchain: official archive checked against the SHA-256 published at go.dev and a
   second source (distribution package or a second download at a different time and network).
3. The Go checksum database (sum.golang.org), whose public key is built into the Go toolchain:
   a public transparency log, so a module version cannot be served differently to us than to
   everyone else.
4. The Sigstore public-good root (TUF), embedded in cosign, for keyless signatures.
5. Maintainer keys for signed tags (cosign SSH key, NATS PGP key), fingerprints recorded.

**Bootstrap order:**
1. Create the disposable VM from the verified image; no credentials, egress through a logging
   proxy limited to the hosts listed for this step.
2. Install Go from the verified archive.
3. Build cosign v3.1.6 from source with `go install` (module integrity via go.sum and the
   checksum database); verify the v3.1.6 tag signature. Then verify the official cosign binary
   with the self-built cosign. Both paths must agree on the release digest, or stop.
4. For each Go-based scanner (OSV-Scanner, Syft, Grype, Trivy, Gitleaks): build from the pinned
   tag with `-trimpath`, and, where the project publishes a signed checksum file or SLSA
   provenance, verify the official binary with cosign or slsa-verifier against the expected
   certificate identity (the project's release workflow) and OIDC issuer. Prefer the
   self-built binary; keep the official one only if both checks pass.
5. Semgrep: install from PyPI with `--require-hashes` into its own virtual environment; check
   PyPI provenance attestations where published; run it with metrics off and a pinned, vendored
   rule set, no network.
6. Reproducibility: repeat steps 3–4 in a second clean VM and compare digests. A difference is
   investigated before the scanner is admitted.
7. Record every digest, signature result, identity and source in the audit ledger, with a
   signed note from you admitting each scanner.

**Isolated execution, permanently:** scanners run only in the disposable VM, with no
credentials and the network closed during scans. Results (SBOMs, reports) leave the VM read-only.

**Scanner databases are dependencies too:** vulnerability databases (OSV data, Grype DB,
Trivy DB) are fetched only from their official sources, pinned by digest for each scan run,
with the digest recorded in the ledger, so any finding can be traced to the database it came
from.

**Re-verification:** on every scanner version change, and quarterly with the Phase 8
maintenance review.

## B. Checksum provenance for dependencies without signatures [A] Δ3.14

A checksum proves only that a file matches what someone published. It counts as provenance
only if it was obtained through a channel independent of the file itself.

**Approved methods, strongest first:**

| Method | Meaning | Accepted for admission |
|---|---|---|
| M1 Signature | cosign or PGP/SSH signature, or SLSA provenance, verified against a publisher identity or key fingerprint confirmed from two independent sources | Yes |
| M2 Source build | Build from the pinned tag's commit hash (recorded in our lock file); Go module integrity through the checksum database; tag signature checked where present | Yes |
| M3 Two-source checksum | The release checksum must match a second, independent source (checksum database, distribution package, or a second retrieval at a different time and network). A mismatch blocks | Yes, for binaries only when M1 and M2 are not possible |
| M4 Single-source checksum | Checksum from the same page as the file | No. Only with a written exception signed by you |

**Method per dependency (to be confirmed at the start of 5.1):**

| Dependency | Finding (17 Dec 2026) | Approved method |
|---|---|---|
| gVisor (runsc) | Tags not signed | M2: build runsc from the pinned commit; official binary only with M3 |
| NATS server | Source tags PGP-signed; binaries without signatures per Scorecard | M1 on the tag (key fingerprint confirmed twice) + M2 build |
| Temporal | Not shortlisted for Stage 1 if Postgres checkpoints are chosen (Document 2 decision) | Defer; if adopted, M2 |
| OpenBao | Release tags exist; not signed by tag | Check 5.1 for published signatures (M1); otherwise M2 |
| Firecracker (Stage 3 option) | Not needed before Stage 3 | Defer to Stage 3 |
| Go-based scanners | See part A | M2 primary, M1 cross-check where published |
| Python packages | PyPI hashes | `--require-hashes` + PyPI attestations (M1) where published; otherwise hash pinned at first admission and checked against a second retrieval (M3) |
| Container images | — | Pin by digest; cosign verification where signed; otherwise rebuild from a pinned Dockerfile (M2) |

**Exit condition for 5.1 (addition):** every admitted dependency has a recorded method (M1–M3)
and result in the ledger; any M4 has your signed exception. Δ3.15

## Decisions for you, Sir (added) Δ3.16
- Approve the scanner bootstrap (part A) as a 5.1 deliverable.
- Approve methods M1–M3 and the rule that M4 needs your signed exception.
- Choose the pinned scanner versions for 5.1: the Revision 2 pins, or the newer releases found
  on 17 Dec 2026 after an OSV re-check.

## Revision 3 change log (proposed)

| ID | Section | Correction | Type |
|---|---|---|---|
| Δ3.11 | Scope | Live tag and signature check of 17 Dec 2026; release assets not verifiable from this session | Precision |
| Δ3.12 | Unsigned releases | NATS tags are PGP-signed; OpenBao has GitHub release tags | Precision |
| Δ3.13 | Admission gate | Scanner bootstrap: trust anchors, order, isolation, databases, re-verification | Security |
| Δ3.14 | Unsigned releases | Checksum provenance methods M1–M4 and per-dependency methods | Security |
| Δ3.15 | Admission gate | 5.1 exit condition: method and result recorded for every dependency | Sequencing |
| Δ3.16 | Decisions | Three decisions added | Consistency |
