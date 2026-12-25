# Sahaba · سَحابة

Keep-alive policies for serverless functions, replayed over two weeks of real Azure Functions traffic.

[![ci](https://github.com/Mustafa-elsherif/sahaba-cloud/actions/workflows/ci.yml/badge.svg)](https://github.com/Mustafa-elsherif/sahaba-cloud/actions/workflows/ci.yml)
[![security](https://github.com/Mustafa-elsherif/sahaba-cloud/actions/workflows/security.yml/badge.svg)](https://github.com/Mustafa-elsherif/sahaba-cloud/actions/workflows/security.yml)
[![licence](https://img.shields.io/badge/licence-MIT-2f68a8)](LICENSE)

A serverless platform has to decide, for every application, when to shut it down. Keep it in memory and the provider pays for idle memory; shut it down and the next call waits for a cold start. Sahaba replays **24,274 applications and 12.5 billion calls** from Azure's public trace of July 2019 under three families of policy, with a simulator in C checked line by line against a Python copy of its rules.

[**Open the page**](https://mustafa-elsherif.github.io/sahaba-cloud/) · [Evaluation](docs/evaluation.md) · [Architecture](docs/architecture.md)

![The page: an overcast sky over Mansoura and the question](docs/images/hero.webp)

## Results

Cold-start share per application over the second week, and memory wasted relative to a fixed ten-minute keep-alive:

![Fewer cold starts, for less memory. Cold starts for the worst quarter of apps, and memory against a ten-minute keep-alive.](docs/diagrams/results.webp)

| Policy | Median app | 3rd quartile | Cold on every call | Memory |
|---|---|---|---|---|
| Fixed, 10 minutes | 6.2% | 50.0% | 16.2% of apps | 1.00× |
| Fixed, 60 minutes | 0.3% | 24.4% | 11.8% | 1.43× |
| Fixed, 4 hours | 0.1% | 16.7% | 10.5% | 1.76× |
| **Hybrid histogram** (Shahrad et al., ATC 2020) | 0.5% | **15.8%** | **5.4%** | 1.11× |
| **Tuned per app**, λ = 1 (this project) | 1.2% | 16.7% | 5.4% | **0.83×** |

- **The paper's policy reproduces.** Learning each application's idle times cuts the third-quartile cold share from 50% to 15.8% and the always-cold applications by two thirds, for 11% more memory. No fixed keep-alive matches it at any memory.
- **Tuning each application buys memory, not cold starts.** Letting every application choose among fourteen settings by its first week saves 25% of the hybrid policy's memory at almost the same third quartile, while the median application gets a little colder.
- **Timers gain most; rare applications cost most.** A half-hourly timer is cold on every call under a ten-minute keep-alive and almost never under the histogram. Applications called less than once an hour stay cold on most calls under every policy, and the hybrid policy spends eight times the memory on them while it learns.

![Each policy as cloud cover in eighths](docs/images/reg.webp)

![Memory against cold starts for every setting](docs/images/front.webp)

![A timer under the hybrid policy: woken just before every call](docs/images/strip.webp)

<p align="center"><img src="docs/images/phone.webp" width="300" alt="The page on a phone"></p>

## Run it

```bash
git clone https://github.com/Mustafa-elsherif/sahaba-cloud && cd sahaba-cloud
make && pip install .
sahaba fetch        # 143 MB from Azure's release, checked against its SHA-256
sahaba prepare      # sums functions into apps, a few minutes
sahaba compare      # four policies side by side
sahaba run hybrid 5 99 2 10
sahaba run tuned 0.3
```

Or in a container: `docker build -t sahaba . && docker run --rm --entrypoint sh sahaba -c 'sahaba fetch && sahaba prepare && sahaba compare'`.

`python scripts/experiment.py` repeats every number in [`docs/results.json`](docs/results.json); CI does so on each push and fails if any changes.

## How it works

![How it works. Azure’s trace: 24,274 apps and 12.5 billion calls in two weeks. First week: How long is each app usually idle?. Three policies: Fixed, histogram, and tuned for each app. Second week: Replayed minute by minute in C. Two costs: Cold starts, and memory that waits.](docs/diagrams/how-it-works.webp)

- [`trace.py`](src/sahaba/trace.py) downloads the trace, checks its digest, and with DuckDB sums each application's functions into its busy minutes.
- [`sim.c`](csrc/sim.c) replays every application minute by minute. Idle-time histograms live in Fenwick trees, so a policy over all 24,274 applications takes one to three seconds.
- [`reference.py`](src/sahaba/reference.py) is the same rules in Python; [`test_parity.py`](tests/test_parity.py) checks both agree on every application and policy, and CI runs it under AddressSanitizer.

## بالعربية

سَحابة تدرس سؤالًا تواجهه كل منصّة حوسبة بلا خوادم: متى نُطفئ التطبيق؟ إبقاؤه في الذاكرة يكلّف، وإطفاؤه يجعل الطلب التالي ينتظر «بداية باردة». أعدنا تشغيل أسبوعين من حركة ٢٤٬٢٧٤ تطبيقًا حقيقيًا على Azure. سياسة الإبقاء الثابت ١٠ دقائق تترك ربع التطبيقات باردة في نصف طلباتها على الأقل، بينما السياسة التي تتعلّم فترات خمول كل تطبيق تخفّض ذلك إلى ١٦٪، وضبط السياسة لكل تطبيق على حدة يوفّر ربع الذاكرة تقريبًا بالنتيجة نفسها.

## Credits

Trace: Azure Public Dataset, Microsoft, CC BY 4.0. Policy: Shahrad et al., USENIX ATC 2020. Photograph: Mansoura's sky by Aimty17, CC BY-SA 4.0. Typefaces: El Messiri, Bricolage Grotesque, DM Mono, SIL OFL. See [CREDITS.md](CREDITS.md).

Code: MIT, Mustafa ElSherif.
