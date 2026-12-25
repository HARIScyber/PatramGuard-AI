# Source Bundle Provenance Report

| Check | Status | Result |
|---|---|---|
| Repository branch and commit | PASS | `phase5/ocr-verification-and-ci`, `f395473b65a101f193a49f567cf4a4c49457d2c7`. |
| Source archive rebuilt | PASS | `colab/artifacts/patramguard_colab_source.zip`, 127 files, SHA-256 is recorded in `colab/artifacts/patramguard_colab_source.zip.sha256`. |
| Manifest source_commit | PASS | Exact current Git HEAD. Manifest also states `source_tree_dirty: true`: the archive contains the working-tree audit fixes, which are not part of commit `f395473` until reviewed and committed. |
| Internal hashes and membership | PASS | Builder scans archive member set and each SHA-256 against manifest. |
| Excluded paths and credentials | PASS | Builder excludes Git/venv/cache/runtime/credential paths and scans content; archive scan checks excluded paths and credential patterns. |
| User-side verification | NOT_RUN | Re-run build after any edits, upload ZIP+sidecar, and let notebook verify before extraction. |

Rebuild: `python colab/scripts/build_source_bundle.py`. The current checksum is in the sidecar; regenerate the bundle after any subsequent edit.
