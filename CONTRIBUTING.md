# Contributing

```bash
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pip install --no-build-isolation --no-deps -e .
ruff check . && ruff format --check .
pytest                               # fabricated data only, about two minutes
JRDB_NATIVE=1 pytest -m native       # real sandbox jobs on macOS or Linux
python scripts/check_results.py --check
python scripts/check_repository.py --history   # refuses data, keys and local paths; run before every push
```

Rules that keep results comparable:

* **Never commit data.** No archives, databases, keys, checkpoints, run directories or model transcripts.
* **The agent-facing contract is frozen.** A change to a prompt, tool schema, tool response or agent-visible error is a protocol change:
  it needs a new `PROTOCOL_VERSION`, an entry in `protocol/revisions.py`, new pins in `tests/test_specification.py` and fresh runs.
* **A run binds the code.** Finish running trajectories before editing `src/`; a resume under changed code is refused.
* **Each default lives in one place**, `config.py` or the module that owns it. Never restate one in the CLI.
* `src/jockeybench/research/` keeps its original formatting. Lint new files, but do not reformat old ones.
