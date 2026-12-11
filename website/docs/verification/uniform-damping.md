---
title: Uniform Damping
icon: material/file-document-outline
---

# Uniform Damping: OpenSees and FemoraX

Two cantilevers carry a 10 t tip mass each, one tuned to 1 Hz and one to 10 Hz,
and both are damped by `model.damping.uniform` at 5 % over 0.5–20 Hz: damping
meant to be the same at every frequency of the band. A short base pulse sets
them vibrating, and the damping ratio is read from the decay of each tip's free
vibration.

<div class="tutorial-actions" markdown>
[:material-code-braces: View source](https://github.com/GeotechUW/Femora/blob/main/examples/verification/uniform_damping.py){ .tutorial-action .tutorial-action--source target="_blank" rel="noopener" }
</div>

| | |
|---|---|
| **Elements** | `dispBeamColumn`, elastic sections, 4 per cantilever; the tip masses as nodal masses |
| **Damping** | `model.damping.uniform(dampingRatio=0.05, freql=0.5, freq2=20.0, fit=...)` on both cantilevers |
| **Process** | A half-sine base acceleration of 0.05 s, then free vibration to 10 s |
| **Analysis** | A detailed transient analysis in both: Newmark (1/2, 1/4), Newton, NormDispIncr $10^{-14}$, 0.002 s |

## Results

![Free vibration of the 1 Hz oscillator](../assets/verification/uniform-damping-1hz.png)

![Free vibration of the 10 Hz oscillator](../assets/verification/uniform-damping-10hz.png)

| Run | 1 Hz oscillator | 10 Hz oscillator |
|---|---|---|
| OpenSees, its fit | 4.494 % (0.899 of the target), 1.068 Hz | 3.991 % (0.798), 11.351 Hz |
| FemoraX, `fit="opensees"` | 4.494 % (0.899), 1.068 Hz | 3.991 % (0.798), 11.351 Hz |
| FemoraX, its own fit (`fit="femorax"`, the default) | 5.000 % (1.000), 0.965 Hz | 5.051 % (1.010), 10.374 Hz |
| OpenSees, the implicit purpose stage's default procedure | 4.385 % (0.877), 1.068 Hz | 3.757 % (0.751), 11.350 Hz |

Measured damping ratio and frequency of the free vibration.

**OpenSees' fit.** With OpenSees' filter weights the two programs give the same
histories within $1.8 \times 10^{-12}$ (1 Hz) and $3.7 \times 10^{-11}$ (10 Hz)
of the peak. The measured damping is 90 % of the target at 1 Hz and 80 % at
10 Hz, and both oscillators are stiffer than undamped (7 % and 14 % higher in
frequency): the filters that give the damping also stiffen the response, more
at higher frequency, and the damping ratio is the damping relative to the
stiffened response.

**FemoraX's fit.** FemoraX fits the same filters so that the measured ratio is
the target across the band (5.00 % and 5.05 % here), and by default scales the
response so that the stiffness is right at the band's geometric mean, 3.2 Hz:
the 1 Hz oscillator is 3.5 % softer and the 10 Hz one 3.7 % stiffer than
undamped. `fit` is a FemoraX option; OpenSees always uses its own weights.

**The Newton test matters here.** The implicit purpose stage's default OpenSees
procedure stops Newton at an energy increment of $10^{-8}$, an absolute
measure. These millimetre motions reach it before Newton has converged, and part
of the damping force is lost (4.39 % and 3.76 %). With a tight test OpenSees
gives FemoraX's result.

## The model and the process

```python
--8<-- "examples/verification/uniform_damping.py:model"
```

```python
--8<-- "examples/verification/uniform_damping.py:process"
```

## Running both programs

```python
--8<-- "examples/verification/uniform_damping.py:verify"
```
