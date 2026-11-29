# Held-out first run (not rewritten)

Run once on 29 Nov 2026 with `mapb lab heldout`; results in `reports/heldout.json`, hash in `reports/heldout.lock`
(`e16cec18…323b6d`).

Disclosure: during the build, held-out seed 31 was run once as a smoke check, after the deadline-aware autoscaler
and the adaptive evaluation were written. Nothing in `src/mapb/platform` or `config/` changed after that run; only
the report, CLI, tests and docs were added.

What it showed, in the order it matters:

1. Savings fell from 45% (dev) to 17% (held-out). Polish, Korean and Arabic have no fine-tuned model, the open
   model is 2 to 12 points worse there, and the gate kept the vendor for almost all Korean and Arabic minutes.
   This is the gate working, and it is also the business case for fine-tuning those languages next.
2. The gate let 0.4% of minutes through below vendor quality (dev: 0%). A one-sided 95% test across about a
   hundred cells lets a few marginal cells pass by design.
3. Routing on point estimates would have saved another EUR 3.1M a year and shipped 37% of minutes below vendor
   quality; self-hosting everything on a fixed fleet shipped 61% below and missed 20% of deadlines (51% of rush).
4. The three-day spike at three times the load did not cause late jobs for the platform with any fleet: once only
   the proven cells are self-hosted, GPU work is small and deadlines are long. Autoscaling and deadline-first
   scheduling made no measurable difference on these worlds.
5. Vendor spend stayed at EUR 9.3M a year, above the EUR 2.4M minimum, so the exit plan here is "keep the
   contract, renegotiate at renewal", unlike dev, where spend fell below the minimum.
