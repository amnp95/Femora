# Verification: OpenSees and FemoraX

Each script builds one Femora model with purpose stages (`model.analysis.gravity`,
`static`, `dynamic`) and writes it twice: `opensees/<name>.tcl` for OpenSees
(`model.export_to_tcl`) and `femorax/<name>.femorax.h5` for FemoraX
(`model.export`). It runs whichever solvers are configured and compares their
VTKHDF output with each other and with a closed form where one exists:

```bash
export FEMORA_OPENSEES=/path/to/OpenSees
export FEMORA_FEMORAX=/path/to/femorax
python examples/verification/elastic_cantilever.py
```

A solver that is not configured is skipped, and the comparison uses the results
of an earlier run when they exist. A script exits with an error when a check
fails. The figures are written next to the runs, under
`example_outputs/verification/<case>/`. FemoraX's test suite runs these scripts
(`system.femora_verification.*`), so every page of the verification gallery
stays true.

`backends.py` holds the steps the cases share: the two exports, the two runs and
the comparison figure.
