# Contributing

Use Python 3.13 and the pinned dependencies on both macOS and Linux. On Ubuntu 22.04/24.04, install
`bubblewrap`, `libseccomp2`, `libarchive-tools`, `lsof` and `build-essential` first:

```bash
sudo apt-get update
sudo apt-get install bubblewrap libseccomp2 libarchive-tools lsof build-essential
```

On Windows, use [WSL2 with Ubuntu 22.04](docs/WINDOWS.md). Run the Python suite inside Linux;
the Windows launcher checks are standalone scripts under `scripts/windows/`.

`lhafile` may compile its C extension, especially on Linux ARM, so system Python installations may also
need `python3.13-dev`.

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pip install --no-build-isolation --no-deps -e .
.venv/bin/ruff check . && .venv/bin/ruff format --check .
.venv/bin/pytest
python3 scripts/windows/test_setup.py
JRDB_NATIVE=1 .venv/bin/pytest -m native  # real macOS or Linux sandbox, fabricated data only
python3 scripts/render_results.py --check
python3 scripts/check_repository.py       # refuses data, keys and local paths in staged files
python3 scripts/check_repository.py --history   # every commit; run before a push
python3 -B scripts/verify_research_provenance.py
```

Linux native tests need permission to create user namespaces (some containers or Ubuntu 24.04 AppArmor
profiles restrict this; CI runs unit tests on Ubuntu 24.04 and native sandbox jobs on Ubuntu 22.04).
Sandbox startup fails closed when isolation is unavailable. Development tests need neither private data
nor `.experiment-host`.

Rules that keep results comparable:

* **One package, separate workflow contracts.** Install from the root. Default `pytest` collects `tests/`
  only. The `jockeybench-research-v1` LLM-as-policy profile is versioned separately from the code-as-policy
  protocol described below.
* **Keep provenance in sync.** After an intentional change under `src/jockeybench/research/`, update the
  migration record with `python3 -B scripts/verify_research_provenance.py --record-migration`, then rerun
  verification and `pytest` (`source-drop-evidence.json` stays unchanged). Imported `research/` modules are
  excluded from blanket reformatting; lint and format new adapters explicitly.

* **Never commit data.** No archives, specification documents, databases, keys, checkpoints, run
  directories or model transcripts. Tests build fabricated archives in memory or in temporary
  directories. `scripts/check_repository.py` runs in CI.
* **The agent-facing contract is frozen.** Any change to a prompt, tool specification, tool response
  or agent-visible error message changes the protocol. `tests/test_specification.py` pins the system
  prompt, the tool specifications, the session task texts and the literal and constant messages of
  raised protocol errors; review messages built at run time and tool-response changes by hand. A protocol change needs a new `PROTOCOL_VERSION`, an
  entry in `protocol/revisions.py`, new pins, and fresh trajectories. Never update
  the pins without recording the change.
* **A checkpoint binds the code.** Editing runtime code changes the code hash, and existing trajectories
  then refuse to resume. Finish or abandon running trajectories before changing code. Platform and
  sandbox changes also require fresh trajectories; never resume or splice one across operating
  systems. CPU fees and predictions are not guaranteed to be identical across platforms.
* **Each default lives in one place.** Run-configuration defaults live in `config.py`; agent and
  provider defaults live in their own module. The CLI imports them rather than restating them.
