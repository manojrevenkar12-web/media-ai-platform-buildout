# AGENTS.md

## What this is
A simulated media-localisation business (subtitling and dubbing: ASR, MT, TTS) and the AI platform a director
would build for it: quality evaluation, eval-gated routing between the vendor, an alternative API and self-hosted
models, a GPU fleet with a deadline-aware autoscaler, and the decisions that go to leadership (build/buy/partner,
vendor exit, team plan). Every number comes from a simulated world with a hidden answer key.

## Invariants (tests enforce the first four)
1. `src/mapb/platform` never imports `mapb.world` or `mapb.lab` and never reads `config/world.yaml`. It sees human
   ratings, prices, capacities and observed orders, nothing else (`tests/test_invariants.py`).
2. Only `src/mapb/world` and `src/mapb/lab` read the truth. The lab scores delivered work against it.
3. Business settings live in `config/` (`platform.yaml`, `team.yaml`); no prices, capacities or salaries in code.
4. An option replaces the vendor only when it is proven, one-sided 95%, at most `non_inferiority_margin` points
   worse (docs/adr/0002). Point estimates alone never move traffic in the `platform` design.
5. Held-out worlds (`splits.heldout`) are run once with `mapb lab heldout`, locked in `reports/heldout.lock`, and
   never tuned to. `reports/FIRST_RUN.md` records that run and is not rewritten. To study a held-out failure, move
   that world to dev and have someone who has not seen the engine write new held-out worlds.
6. `reports/*.json` and the README block between `<!-- results:start -->` and `<!-- results:end -->` are generated
   by `mapb lab dev` and `mapb report`. Do not edit them by hand.

## Commands
- `pip install -e ".[dev]"`
- `python -m pytest -q -m "not pipeline"`: unit and invariant tests, under a second.
- `python -m pytest -q`: also runs a full dev world (a few seconds).
- `mapb smoke`, `mapb lab dev`, `mapb report`, `mapb lock check`.
- `ruff check src tests`.

## Layout
- `src/mapb/world/`: the hidden truth and the simulated raters.
- `src/mapb/platform/`: evaluation, routing, fleet, decisions. This is the product.
- `src/mapb/lab/`: designs, scoring, reports, the held-out lock.
- `config/`: world (truth), platform (prices, GPUs, evaluation, contract), team (roles, costs, needs).
