# media-ai-platform-buildout

An AI platform for media localisation, built and run in a simulated business: subtitling and dubbing orders that
need speech recognition (ASR), machine translation (MT) and speech synthesis (TTS) in several languages, served by
the current vendor, an alternative API or self-hosted models on a shared GPU fleet. The platform decides which
option serves each service, language and content type, runs the fleet against delivery deadlines, and produces
what a platform director takes to leadership: a build/buy/partner scorecard, a vendor-exit plan against the
contract's minimum commitment, and the team to hire from zero across Germany and the US.

**Everything is simulated.** The world has a hidden answer key (the true quality of every option), so each design
can be scored on what it actually delivered. Held-out worlds with new languages and a load spike were run once and
locked.

## The question

The vendor costs EUR 0.60, 0.90 and 2.40 per media minute for ASR, MT and TTS. Self-hosted models cost cents of GPU
time. But a worse model costs more in human post-editing than it saves, and viewers notice. Where is it safe and
worth it to move off the vendor, and what does the platform and team cost?

## How it works

```
orders (hourly)  ──►  routing per service × language × content  ──►  vendor API / alternative API / GPU fleet
                         ▲                                                    │
human ratings ──► adaptive evaluation ──► non-inferiority gate                ▼
                                                              deadline-aware autoscaler, earliest deadline first
                                                                              │
                              scorecard · vendor exit · team plan  ◄──  cost per media minute, quality, deadlines
```

- **Evaluation** (`platform/evaluate.py`): every cell starts with 20 human ratings (rater noise 8 points). More
  ratings go to the cheapest open challenger in a cell while the annual saving at stake is 20 times the cost of the
  next batch, up to 320 per cell (ADR 0003).
- **Gate** (`platform/route.py`): an option replaces the vendor only if it is proven, one-sided 95%, at most 1.5
  points worse. Among proven options the cheapest total cost wins: fee or GPU time plus the post-editing its
  quality leaves (ADR 0002).
- **Fleet** (`platform/fleet.py`): API capacity per provider per hour, GPUs with a one-hour provisioning lag, an
  autoscaler sized to what the deadlines need (ADR 0004), earliest-deadline-first scheduling.
- **Decisions** (`platform/decide.py`): the scorecard, the vendor-exit check against the EUR 2.4M minimum and the
  90-day notice, and a hiring order computed from what each self-hosted service needs and the savings it unlocks.
- **Lab** (`lab/`): eight designs on the same orders and ratings: the status quo, the cheapest API, self-host
  everything, the platform, and four ablations (no gate, flat evaluation, fixed fleet, first come first served).

## Results

<!-- results:start -->

Simulated. Dev worlds (seeds [1, 2], languages de, fr, es, it, ja): the platform costs **EUR 2.67** per media minute against EUR 4.87 for the vendor (**-45%**), with 0.0% of minutes below vendor quality and 0.0% of jobs late.

### Dev worlds

| Design | EUR per media minute | of which post-editing | Minutes below vendor quality | Jobs late | Rush jobs late | GPU utilisation | Annual run-rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| Status quo: everything through the current vendor | 4.87 | 2.52 | 0.0% | 0.0% | 0.0% | — | EUR 25.4M |
| Cheapest API for every service | 4.19 | 3.11 | 79.3% | 0.0% | 0.0% | — | EUR 21.9M |
| Self-host everything on a fixed fleet | 2.22 | 1.96 | 3.0% | 0.0% | 0.0% | 72.7% | EUR 11.6M |
| **Platform: eval-gated routing, autoscaling, deadline-first scheduling** | 2.67 | 1.95 | 0.0% | 0.0% | 0.0% | 77.0% | EUR 14.0M |
| Platform, routing on point estimates (ablation) | 2.42 | 1.97 | 3.4% | 0.0% | 0.0% | 77.4% | EUR 12.6M |
| Platform, same 20 ratings in every cell (ablation) | 3.64 | 2.08 | 0.0% | 0.0% | 0.0% | 74.8% | EUR 19.0M |
| Platform, fixed fleet sized to the first week's average (ablation) | 2.67 | 1.95 | 0.0% | 0.0% | 0.0% | 73.2% | EUR 14.0M |
| Platform, first come first served (ablation) | 2.67 | 1.95 | 0.0% | 0.0% | 0.0% | 77.0% | EUR 14.0M |

### Held-out worlds (run once, locked in `reports/heldout.lock`)

Seeds [31, 32, 33]; languages de, fr, pl, ko, ar (three without a fine-tuned model); a three-day order spike at three times the normal load. The platform: EUR 4.19 against EUR 5.02 (-17%).

| Design | EUR per media minute | of which post-editing | Minutes below vendor quality | Jobs late | Rush jobs late | GPU utilisation | Annual run-rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| Status quo: everything through the current vendor | 5.02 | 2.69 | 0.0% | 0.0% | 0.0% | — | EUR 31.9M |
| Cheapest API for every service | 4.45 | 3.38 | 78.3% | 0.0% | 0.0% | — | EUR 28.3M |
| Self-host everything on a fixed fleet | 3.60 | 3.38 | 61.2% | 20.1% | 50.7% | 86.1% | EUR 22.9M |
| **Platform: eval-gated routing, autoscaling, deadline-first scheduling** | 4.19 | 2.45 | 0.4% | 0.0% | 0.0% | 73.4% | EUR 26.6M |
| Platform, routing on point estimates (ablation) | 3.69 | 2.91 | 36.8% | 0.0% | 0.0% | 77.3% | EUR 23.5M |
| Platform, same 20 ratings in every cell (ablation) | 4.43 | 2.47 | 0.3% | 0.0% | 0.0% | 67.3% | EUR 28.2M |
| Platform, fixed fleet sized to the first week's average (ablation) | 4.18 | 2.45 | 0.4% | 0.0% | 0.0% | 86.3% | EUR 26.6M |
| Platform, first come first served (ablation) | 4.19 | 2.45 | 0.4% | 0.0% | 0.0% | 73.4% | EUR 26.6M |

### Vendor exit (held-out, first seed)

Annual vendor spend EUR 14.9M today, EUR 9.3M after routing. Vendor spend stays above the minimum commitment; keep the contract and revisit at renewal.

### Vendor exit (dev, first seed)

Annual vendor spend EUR 12.2M today, EUR 1.5M after routing. Projected vendor spend falls below the EUR 2,400,000 minimum: renegotiate to a usage-based tier at least 90 days before renewal, then move traffic in phases (shadow, 10%, 50%, 100% per language) once each cell is proven.

### Team plan from zero (dev, first seed)

| Month | Role | Location | Annual cost |
|---:|---|---|---:|
| 1 | platform lead | Germany | EUR 165,000 |
| 1 | mlops engineer | Germany | EUR 120,000 |
| 2 | sre | Germany | EUR 115,000 |
| 2 | data engineer | Germany | EUR 110,000 |
| 3 | applied ml mt | Germany | EUR 125,000 |
| 3 | integration engineer | Germany | EUR 105,000 |
| 4 | applied ml asr | US | EUR 125,000 |
| 4 | applied ml tts | US | EUR 130,000 |

Team cost EUR 995,000 a year, included in the platform's cost per minute.

### Build, buy or partner (dev, first seed)

| Service | Language | Call | Estimated saving | Content types still open |
|---|---|---|---:|---|
| ASR | de | build: self-host fine-tuned model (100% of minutes) | 68.7% | — |
| MT | de | build: self-host fine-tuned model (100% of minutes) | 51.8% | — |
| TTS | de | build: self-host fine-tuned model (72% of minutes) | 51.8% | — |
| ASR | fr | build: self-host fine-tuned model (85% of minutes) | 66.9% | — |
| MT | fr | build: self-host fine-tuned model (100% of minutes) | 52.2% | — |
| TTS | fr | build: self-host fine-tuned model (61% of minutes) | 45.8% | drama |
| ASR | es | build: self-host fine-tuned model (91% of minutes) | 73.6% | — |
| MT | es | build: self-host fine-tuned model (100% of minutes) | 50.9% | — |
| TTS | es | build: self-host fine-tuned model (100% of minutes) | 73.6% | — |
| ASR | it | build: self-host fine-tuned model (100% of minutes) | 62.1% | — |
| MT | it | build: self-host fine-tuned model (100% of minutes) | 48.9% | — |
| TTS | it | keep the vendor (66% of minutes) | 25.3% | sports, drama |
| ASR | ja | build: self-host fine-tuned model (100% of minutes) | 60.8% | — |
| MT | ja | build: self-host fine-tuned model (100% of minutes) | 51.3% | — |
| TTS | ja | keep the vendor (52% of minutes) | 34.3% | drama |

<!-- results:end -->

## What did not hold up

- **Savings depend on fine-tuned models.** 45% on dev, 17% on held-out, where three of five languages have no
  fine-tuned model. The scorecard says where fine-tuning would pay next.
- **The gate is not perfect.** It let 0.4% of held-out minutes through below vendor quality; a 95% test over about a
  hundred cells lets a few marginal ones pass. A canary on live post-edit effort would catch them; it is not built.
- **Autoscaling and deadline-first scheduling made no difference here.** Once only proven cells are self-hosted,
  GPUs are 0.6-2% of cost and deadlines are long, so a fixed fleet met every deadline, even through the spike.
  The money is in quality and post-editing, not in GPU efficiency.
- **Evaluation is expensive.** Monthly re-rating is 3-7% of cost per minute. It pays (EUR 5M a year on dev
  against a flat plan), but a cheaper automatic quality estimate would cut it.

## Limits

- Simulated quality, prices, salaries and orders; numbers show how the designs compare, not what a real business
  would see. Prices and capacities are in `config/platform.yaml`, roles and costs in `config/team.yaml`.
- Quality is one number per service, language and content type; real quality varies per title and speaker.
- A job's ASR, MT and TTS steps run in parallel in the fleet model; real pipelines are sequential.
- Team cost is a flat annual figure from month one; ramp-up, hiring time and attrition are not modelled.
- Held-out seed 31 was run once during the build as a smoke check (see `reports/FIRST_RUN.md`).

## Run it

```
pip install -e ".[dev]"
python -m pytest -q          # unit, invariant and pipeline tests
mapb lab dev && mapb report  # dev worlds, reports/dev.json, README block
mapb lock check              # re-run the held-out worlds and compare with reports/heldout.lock
```

Invariants and conventions: [AGENTS.md](AGENTS.md). Repeatable tasks: [SKILLS.md](SKILLS.md). Decisions:
[docs/adr](docs/adr).
