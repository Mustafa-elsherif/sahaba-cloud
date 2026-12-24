# Evaluation

Raw numbers: [`results.json`](results.json). Repeat them with `sahaba fetch && sahaba prepare && python scripts/experiment.py`, about two minutes; preparing the trace takes a few more.

## Data

Azure Functions' public trace of July 2019 (Shahrad et al., *Serverless in the Wild*, USENIX ATC 2020), release `dataset-functions-2019`, SHA-256 `aff8b3ca…0d89`: per-minute invocation counts of every function for 14 days, with each application's memory. Functions are summed into their application, since an application is loaded and unloaded as a whole: **24,274 applications, 12,495,810,846 invocations in 90,613,408 busy minutes.** The first week warms every policy up; everything below is scored on the second, over the 22,026 applications called in it.

## Method

Time moves in one-minute steps, the trace's resolution. A minute with invocations that finds the application unloaded is one cold start; the others that minute are warm. The **cold share** of an application is its cold starts over its invocations. Memory **wasted** is every minute an application is loaded with no invocation, times its memory (150 MB for the 3% with none recorded), shown relative to a fixed 10-minute keep-alive, the default the paper compares against.

Three families:

- **Fixed K**: loaded for K minutes after each call.
- **Hybrid histogram**, the paper's policy: each application learns a histogram of its idle times up to four hours. After each call it is unloaded and loaded back at the 5th percentile less 10%, then kept until the 99th percentile plus 10%. When most idle times are longer than four hours, the next one is forecast and the application is loaded from 85% to 115% of it. The paper uses ARIMA for that forecast; Sahaba uses the mean of the last four long idle times.
- **Tuned**, Sahaba's addition: each application replays fourteen candidates (seven fixed, seven hybrid settings) over the first week and keeps, for the second, the one with the lowest cold share plus λ times its average wasted memory in GB. Applications with fewer than 20 busy minutes in the first week keep the hybrid policy.

## Results

Cold share per application, second week:

| Policy | Median | 3rd quartile | 90th percentile | Always cold | Memory |
|---|---|---|---|---|---|
| fixed 1 | 50.0% | 100.0% | 100.0% | 27.1% | 0.29× |
| fixed 2 | 47.16% | 99.95% | 100.0% | 24.46% | 0.51× |
| fixed 5 | 12.96% | 67.74% | 100.0% | 17.33% | 0.84× |
| fixed 10 | 6.15% | 50.0% | 100.0% | 16.2% | 1.00× |
| fixed 15 | 3.16% | 49.08% | 100.0% | 15.11% | 1.09× |
| fixed 20 | 2.38% | 44.44% | 100.0% | 14.85% | 1.15× |
| fixed 30 | 1.39% | 34.15% | 100.0% | 14.07% | 1.25× |
| fixed 45 | 1.01% | 33.33% | 100.0% | 13.87% | 1.35× |
| fixed 60 | 0.35% | 24.44% | 100.0% | 11.75% | 1.43× |
| fixed 90 | 0.2% | 22.22% | 100.0% | 11.58% | 1.51× |
| fixed 120 | 0.14% | 20.0% | 100.0% | 11.2% | 1.57× |
| fixed 180 | 0.1% | 18.18% | 100.0% | 10.89% | 1.67× |
| fixed 240 | 0.07% | 16.67% | 100.0% | 10.54% | 1.76× |
| hybrid 5/99 (the paper's) | 0.47% | 15.79% | 57.14% | 5.38% | 1.11× |
| hybrid 1/99 | 0.31% | 15.58% | 57.14% | 5.38% | 1.19× |
| hybrid 5/99.9 | 0.3% | 15.61% | 57.14% | 5.38% | 1.15× |
| hybrid 10/90 | 1.56% | 18.75% | 57.14% | 5.43% | 0.91× |
| hybrid no pre-warming | 0.25% | 15.58% | 57.14% | 5.38% | 1.31× |
| hybrid 5/99, 10-minute fallback | 0.5% | 19.19% | 57.14% | 6.08% | 1.05× |
| hybrid 5/99, 60-minute fallback | 0.48% | 16.67% | 57.14% | 5.69% | 1.07× |
| tuned 0.01 | 0.15% | 15.79% | 57.14% | 5.35% | 1.27× |
| tuned 0.03 | 0.17% | 15.91% | 57.14% | 5.35% | 1.20× |
| tuned 0.1 | 0.27% | 16.0% | 57.14% | 5.35% | 1.10× |
| tuned 0.3 | 0.51% | 16.27% | 57.14% | 5.36% | 0.99× |
| tuned 1 | 1.24% | 16.67% | 57.14% | 5.37% | 0.83× |
| tuned 3 | 2.71% | 20.0% | 57.14% | 5.4% | 0.67× |
| tuned 10 | 4.65% | 28.17% | 57.14% | 5.68% | 0.52× |

**The paper's policy holds up.** At 1.11 times the memory of a fixed 10-minute keep-alive, it cuts the third-quartile cold share from 50% to 15.8% and the applications that are cold on every call from 16.2% to 5.4%. No fixed keep-alive comes close: four hours of keep-alive uses 1.76 times the memory and still leaves 16.7% at the third quartile.

**Per-application tuning buys memory, not fewer cold starts.** Tuned with λ = 0.3 matches the fixed 10-minute memory (0.99×) at almost the hybrid's cold starts (16.3%); λ = 1 saves 17% of the memory for 16.7%. The median application pays: its cold share rises from 0.5% to 1.2%. The 90th percentile and the always-cold share do not move under any setting, because those applications are called too rarely for any of the first week's evidence to help.

## Where it helps

Third-quartile cold share, and memory relative to fixed 10 within each group:

| Group | Apps | Fixed 10 | Hybrid | Tuned λ=1 |
|---|---|---|---|---|
| http | 7,939 | 50.0% | 25.0% · 1.80× | 25.0% · 1.40× |
| timer | 8,419 | 100.0% | 3.61% · 0.70× | 6.67% · 0.58× |
| event | 987 | 11.3% | 1.98% · 1.46× | 3.83% · 1.00× |
| queue | 3,076 | 23.94% | 7.83% · 1.82× | 9.55% · 1.09× |
| storage | 507 | 41.19% | 20.0% · 1.86× | 20.0% · 1.22× |
| orchestration | 508 | 10.5% | 3.85% · 1.76× | 6.06% · 0.77× |
| others | 590 | 1.07% | 0.74% · 0.65× | 1.0% · 0.61× |
| under once an hour | 9,778 | 100.0% | 57.14% · 7.86× | 57.14% · 6.73× |
| hourly to every few minutes | 5,041 | 48.0% | 0.78% · 1.10× | 1.79% · 0.73× |
| more often | 7,207 | 0.0% | 0.03% · 0.70× | 0.05% · 0.54× |

Timers are where learning idle times pays most: a fixed 10-minute keep-alive misses nearly every call of an application called every half hour, while the histogram loads it a minute or two before each call, with less memory. The cost sits in the applications called less than once an hour: the hybrid policy keeps them for the four-hour range of its histogram while it has too few idle times to trust, at almost eight times the memory of a fixed keep-alive, and still leaves the third quartile cold on more than half its calls.

## Where the hybrid policy's memory goes

While an application's histogram holds fewer than ten idle times, the hybrid policy keeps it for the histogram's four-hour range. Shortening that fallback to an hour or ten minutes saves only 4% to 5% of the memory and costs one to three and a half points at the third quartile, so the fallback is not what makes rare applications expensive. What remains is the forecast for gaps longer than four hours: an application called every ten hours is kept loaded for three of them, from 85% to 115% of its forecast gap.

What the tuned policy picked at λ = 1:

| Candidate | Apps |
|---|---|
| hybrid 5/99 | 14,498 |
| hybrid 25/75 | 1,867 |
| fixed 1 | 1,823 |
| fixed 240 | 935 |
| fixed 10 | 890 |
| fixed 60 | 754 |
| fixed 5 | 702 |
| hybrid 10/90 | 696 |
| fixed 120 | 602 |
| fixed 20 | 580 |
| hybrid 5/95 | 464 |
| hybrid 5/99.9 | 269 |
| hybrid 1/99 | 127 |
| hybrid 0/99, any CV | 67 |

## Limits

- One-minute resolution: two calls a few seconds apart in one minute are one decision, and execution time is not modelled, so wasted memory is an upper bound on what an application holds while running.
- Memory is the application's average allocation, not its peak.
- The forecast for long gaps is a mean, not the paper's ARIMA; it affects the applications whose gaps are mostly over four hours.
- One provider, two weeks of July 2019.
