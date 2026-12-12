---
title: Layered Elastic Soil Column
icon: material/file-document-outline
---

# Layered Elastic Soil Column: OpenSees and FemoraX

The [layered elastic soil column example](../examples/layered-elastic-soil-column.md)
defines the 1 m × 1 m, 18 m deep column, its five mesh layers and the
50 s frequency sweep. Both solvers first equilibrate the soil under gravity.
Rayleigh damping is 3% at 2.76 Hz and 13.84 Hz.

The comparison asks two questions. How closely do the solvers agree when
they use the same integration scheme? How accurately do they reproduce
the resonant frequencies of the layered deposit?

## Matched time integration

Both solvers use Newton iterations and Newmark average acceleration
($\gamma=1/2$, $\beta=1/4$) with a 0.001 s step.

```python
model.analysis.dynamic(final_time=50.0, scheme="implicit", dt=0.001)
```

![Transfer functions with the same procedure](../assets/verification/layered-elastic-soil-column-same-procedure.png)

The largest difference in relative surface acceleration was
$2 \times 10^{-10}$ of the OpenSees peak. The automated check allows
$10^{-6}$ of that peak.

## Default time integration

With `model.analysis.dynamic(final_time=50.0)`, OpenSees uses the implicit
scheme at the record’s 0.001 s interval. FemoraX uses explicit central
differences at 0.9 of the stable step, about 0.00075 s.

![Transfer functions with each solver's default](../assets/verification/layered-elastic-soil-column-own-defaults.png)

The maximum difference rose to $2.2 \times 10^{-2}$ of the peak. The
fourth resonance shows the clearest shift between the two schemes.

## Resonance peaks

Each entry gives the frequency and the surface-to-base amplification.
The analytical calculation combines the three dense Ottawa mesh layers
into one stratum and uses a stiff rock base.

| Peak | Analytical | OpenSees | FemoraX, same procedure | FemoraX, explicit |
|---|---|---|---|---|
| 1 | 3.55 Hz, 26.2 | 3.52 Hz, 26.6 | 3.52 Hz, 26.6 | 3.52 Hz, 26.6 |
| 2 | 9.10 Hz, 12.0 | 9.06 Hz, 12.0 | 9.06 Hz, 12.0 | 9.06 Hz, 11.9 |
| 3 | 15.65 Hz, 5.41 | 15.58 Hz, 5.38 | 15.58 Hz, 5.38 | 15.58 Hz, 5.38 |
| 4 | 21.00 Hz, 3.20 | 20.72 Hz, 3.13 | 20.72 Hz, 3.13 | 20.86 Hz, 3.15 |

All four numerical peak frequencies are within 1.4% of the analytical
values. At the fourth peak the explicit result is closer to the analytical
frequency.

## Reproduce the comparison

Set `FEMORA_OPENSEES` and `FEMORA_FEMORAX` to the two executables and run
the comparison from the repository root.

```bash
python examples/verification/layered_elastic_soil_column.py
```

The script interpolates relative surface acceleration onto a common
0.002 s grid before comparing histories. It adds the base motion for the
transfer function. Only the matched procedure has a pass/fail tolerance.

??? note "Mesh count in the original report"
    The original summary lists 18 elements. The five layer subdivisions
    give 2 + 2 + 5 + 12 + 4 = 25 `SSPbrick` elements in the current script.
    The published curves and peak values above are unchanged.
