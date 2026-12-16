# Staged bent pilot

From an empty working directory run the absolute path to rotated_two_pile_bent.py with the Femora Python environment. This exports model.femorax.h5 for the standalone 0° CPU experiment in FemoraX on experimental/adaptive-gravity. See docs/adaptive-gravity-handoff.md there. The pilot uses 0.05 s of shaking.

The optional --study path uses the installed solver and its gravity defaults for four long runs. It does not enable the research solver. That path and the VTKHDF reduction are drafts pending end-to-end validation. The published example remains in the parent directory.
