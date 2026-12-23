# Preparing the data

JockeyBench reads JRDB member data: fixed-width archives sold by subscription at [jrdb.com](https://jrdb.com/order).
**Nothing from JRDB is distributed here.** Keep archives, databases, keys and run outputs on your own machine, under your own
agreement; pseudonymised records are still JRDB data. Never attach them to issues or pull requests.

Commands that read real data run only in a checkout containing `.experiment-host` (`touch .experiment-host`), a guard against
accidents. On Linux, install the system packages listed in the [README](../README.md#quick-start) first.

## 1. Place the archives

Download them with your own account; the importer has no downloader.

```text
data/raw/Bac/BAC_2024.lzh     yearly packs or daily files (BAC240106.zip), exactly as downloaded
data/raw/Kyi/...  data/raw/Sed/...
data/docs/Bac/bac_doc.txt     JRDB's specification documents
data/private/                 the built databases and the key
```

`jockeybench data layouts` lists the folder and specification of each record type: BAC, KAB, KYI, UKC, KKA, CYB, CHA, JOA, TYB, SED,
SKB, SRB and HJC. Cards need at least BAC and KYI; other missing types lower coverage and are listed in the build receipt.

For the paper's window, import 2015 to 2024. The importer accepts 2015 to 2025; 2026 is a sealed holdout and is never read.

## 2. Hash, build and key

```bash
jockeybench data manifest --raw data/raw --start 2015-01-01 --end 2024-12-31 --fetched-at 2026-01-15T12:00:00+09:00
jockeybench data build --raw data/raw --docs data/docs --database data/private/built.sqlite --start 2015-01-01 --end 2024-12-31
jockeybench data anonymize --source data/private/built.sqlite --output data/private/expanded.sqlite --key data/private/namespace.key
```

* `manifest` records the hash of every archive and the download time you give it. `build` refuses an archive that no longer matches.
* `build` decodes the archives through a reviewed field list ([`importer/fields.py`](../src/jockeybench/importer/fields.py)) into one
  row per race and per runner, and writes a receipt with counts beside the database.
* `anonymize` copies the database and keys its race tokens with a private 32-byte key. At run time, horse, jockey, trainer and pedigree
  identifiers are keyed the same way, so names and registration numbers never reach an agent.

All commands refuse to overwrite an existing output.

## What an agent can see

The database also holds odds, payouts and comments. The boundary is the runtime's projection onto 97 whitelisted fields
([`data/fields.py`](../src/jockeybench/data/fields.py)), not the database: prices are read only by the evaluator and by
`jockeybench analyze`. Publication times are reconstructed from JRDB's schedule, since original timestamps are not archived.
