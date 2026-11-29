# SKILLS.md: repeatable tasks

## Add a language
1. Add the language's offsets per option to `config/world.yaml` (truth) and its share to a dev split only.
2. Run `mapb lab dev`. The adaptive evaluation rates the new cells; the gate keeps the vendor until a cheaper
   option is proven. Check the scorecard rows for the language in the README.
3. Never add the language to the held-out split after seeing results.

## Change a price or a contract term
Edit `config/platform.yaml`, run `mapb lab dev && mapb report`, and read the vendor-exit line.

## Add a role or change who a service needs
Edit `config/team.yaml`. The hiring order is computed (shared platform roles first, then applied roles by the
savings they unlock); do not order it by hand.

## Add a design or an ablation
Add it to `DESIGNS` and `LABELS` in `src/mapb/lab/run.py`, add a test in `tests/test_lab.py` that states what the
ablation should show, run `mapb lab dev && mapb report`.

## Check the held-out lock
`mapb lock check`. A mismatch means the engine or the world changed after the held-out run: say so in the change,
do not re-lock.
