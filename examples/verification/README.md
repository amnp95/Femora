# Verification: OpenSees and FemoraX

The cantilever check runs the [tutorial](../tutorials/elastic_cantilever.py)
and compares all ten steps with beam theory. Set `FEMORA_OPENSEES` to
include OpenSees in the comparison.

```bash
python examples/verification/elastic_cantilever.py
```

The remaining cases use the shared export and execution helpers. For example,
to compare the layered elastic column with two installed solvers, run

```bash
export FEMORA_OPENSEES=/path/to/OpenSees
export FEMORA_FEMORAX=/path/to/femorax
python examples/verification/layered_elastic_soil_column.py
```

For these cases, a solver that is not configured is skipped, and the comparison uses the results
of an earlier run when they exist. A script exits with an error when a check
fails. The figures are written next to the runs, under
`example_outputs/verification/<case>/`. FemoraX's test suite runs these scripts
(`system.femora_verification.*`), so every page of the verification gallery
stays true.

`backends.py` holds the steps the cases share: the two exports, the two runs and
the comparison figure.

| Script | Checked against | Programs |
|---|---|---|
| `elastic_cantilever.py` | Euler-Bernoulli's tip deflection | OpenSees, FemoraX |
| `layered_elastic_soil_column.py` | the analytical transfer function | OpenSees, FemoraX |
| `nonlinear_layered_soil_column.py` | each other (the same procedure) | OpenSees, FemoraX |
| `braced_frame.py` | each other (earthquake and pushover) | OpenSees, FemoraX |
| `rc_fiber_column.py` | each other (the same procedure) | OpenSees, FemoraX |
| `laterally_loaded_pile.py` | each other: OpenSees' penalty interface approaching FemoraX's exact one | OpenSees, FemoraX |
| `drm_box.py` | the free field written in the H5DRM file | OpenSees, FemoraX |
| `staged_construction.py` | the closed form of construction in lifts | FemoraX only |
| `uniform_damping.py` | the target damping ratio; each other with OpenSees' fit | OpenSees, FemoraX |

`performance_plot.py` draws the figure of the *Performance and Scaling* page from
its measurements (`website/docs/assets/verification/performance-lonestar6.csv`);
the runs themselves are described on that page.
