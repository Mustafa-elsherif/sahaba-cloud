# Contributing

```bash
make && pip install -e ".[dev]"
ruff check . && ruff format --check . && pytest -q
```

A change to a policy goes into both `csrc/sim.c` and `src/sahaba/reference.py`; `tests/test_parity.py` must still find them identical on every application. New results come from the whole replay, `python scripts/experiment.py`, which CI repeats and compares.
