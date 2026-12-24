# Architecture

```
GitHub release (pinned SHA-256) ──► trace.fetch ──► 40 CSV files, 2 GB
                                     trace.prepare (DuckDB) ──► per-app busy minutes ──► data/apps.npz
                                                                                         data/apps.bin
csrc/sim.c  ◄── sim.run(policy) ────────────────────────────────────────────────────────┘
   │  one pass per app, minute by minute
   └──► per-app invocations, cold starts, idle loaded minutes ──► metrics.summary ──► results.json
reference.py: the same rules in Python, checked against the C code app by app in tests/test_parity.py
```

**Sparse minutes.** Of the 20,160 minutes in two weeks, an application is busy in a few of them, and only those are stored: 90.6 million busy minutes for 24,274 applications. The simulator walks them in order and works out the loaded minutes in each gap from the window the policy chose after the last call, so a policy costs one pass, one to three seconds for every application.

**Histograms in a Fenwick tree.** The hybrid policy needs two percentiles of an application's idle times after every call. Each histogram is a Fenwick tree over its 240 one-minute bins, so a percentile costs eight steps, not 240. The coefficient of variation that decides whether the histogram is trusted is recomputed only as it grows by an eighth; the Python mirror does the same, so both give identical decisions.

**Tuned policy.** For each application the simulator replays all fourteen candidates over the first week, keeps the cheapest, and replays only that one over both weeks. It is deterministic: ties keep the hybrid policy.

**Safety of input.** The simulator checks the header, counts and offsets of its input before using them and refuses truncated files. Tests run under AddressSanitizer and UndefinedBehaviorSanitizer in CI.
