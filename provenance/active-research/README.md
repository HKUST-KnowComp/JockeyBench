# LLM-as-policy source provenance

The LLM-as-policy code in [`src/jockeybench/research`](../../src/jockeybench/research) was imported from an
earlier standalone package. This directory keeps the file hashes of that package and of the current code.
It is not installable; use the [LLM-as-policy guide](../../docs/RESEARCH.md) for commands.

* `metadata/source-manifest.json`, `initial-source-manifest.json` and the other original manifests describe
  the earlier package: 128 published Python files, plus 27 files that were not published.
* `metadata/migration-manifest.json` maps each published file to its current path, with both SHA-256 values.
* `metadata/source-drop-evidence.json` holds the hashes of the original manifests.

From the repository root:

```bash
python -B scripts/verify_research_provenance.py
```

The verifier checks the manifests, the current file hashes, syntax and import resolution. It runs no model
and reads no data. After an intended source change, record it with `--record-migration` and verify again.
