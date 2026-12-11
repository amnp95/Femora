---
title: Performance and Scaling
icon: material/speedometer
---

# Performance and Scaling: OpenSees and FemoraX

How long a fully plastic soil model takes in each program, on one node and
across many. Every number here comes from a run of the same model in both
programs, with the hardware, the versions and the commands stated; the raw
measurements are in
[`performance-lonestar6.csv`](../assets/verification/performance-lonestar6.csv).

## The model

A box of loose sand 100 m deep on a fixed base, with laminar side boundaries,
in 1 m `SSPbrick` elements: four layers of `PressureDependMultiYield` (20 yield
surfaces), its moduli growing with confinement. It is brought to rest under its
own weight (elastic, then the sand switched to its own law), then shaken at the
base by three cycles of a 0.4 g, 2 Hz sine, for 2 s in all. The shaking makes
every element yield: on a column of the same profile, every element's
deviatoric stress changes by at least 0.55 of its strength, where 0.10 already
crosses its first yield surface.

Both programs run the shaking explicitly (`ExplicitDifference`, lumped mass)
at the same step, 0.92 ms, 0.9 of the stable step; FemoraX shortens it a little
as the sand stiffens (2,279 steps against OpenSees' 2,175). The two programs'
files come from one generator (FemoraX's `benchmarks/scaling/make_box.py` and
`make_box_tcl.py`). Their motions agree: on a 4 × 4 × 100 column, the top
displacement within $8.8 \times 10^{-6}$ of its peak over the first 0.5 s, the
peak (0.297 m) and the final settlement (0.494 m) to four digits.

## One node (Lonestar6)

![Time of a shaking step against the number of elements, OpenSees on one core and FemoraX on 128 CPU cores and on one A100](../assets/verification/performance-lonestar6.png)

Time of one shaking step, in milliseconds:

| Elements | Equations | OpenSees, one core | FemoraX, 128 cores | FemoraX, one A100 |
|---:|---:|---:|---:|---:|
| 10,000 | 24,600 | 107.0 | 0.750 | 0.661 |
| 102,400 | 288,600 | 937.8 | 5.38 | 3.90 |
| 1,000,000 | 2,940,600 | | 46.8 | 36.7 |
| 5,017,600 | 14,919,000 | | 285.7 | 179.3 |
| 9,985,600 | 29,767,800 | | 423.2 | |

The whole run (gravity, the switch to plastic, 2 s of shaking), in seconds:

| Elements | OpenSees, one core: gravity / shaking / all | FemoraX, 128 cores: gravity / shaking / all | FemoraX, one A100: gravity / shaking / all |
|---:|---:|---:|---:|
| 10,000 | 4.1 / 232.8 / 237.7 | 1.6 / 1.7 / 3.7 | 1.3 / 1.5 / 3.9 |
| 102,400 | 1,968.8 / 2,039.6 / 4,013 | 15.5 / 12.3 / 31.5 | 8.5 / 8.9 / 22.8 |
| 1,000,000 | | 163.3 / 106.6 / 301.3 | 89.5 / 83.7 / 223.2 |
| 5,017,600 | | 901.7 / 651.1 / 1,721.6 | 401.4 / 408.7 / 1,060.1 |
| 9,985,600 | | 1,308.1 / 964.6 / 2,589.9 | |

What the measurements show:

- **A step of the shaking.** At 102,400 elements a step takes 938 ms in
  OpenSees on one core, 5.4 ms in FemoraX on the node's 128 cores (174 times
  less) and 3.9 ms on the A100 (240 times less). Counting every core, FemoraX
  spends 0.69 core-seconds a step (128 × 5.4 ms) where OpenSees spends 0.94.
- **Growth with the model.** From a million elements on, FemoraX's step grows
  about in proportion to the model (ten times the elements, nine times the time
  on the CPUs); smaller boxes do not fill the node, and their steps grow more
  slowly. The A100 is 1.1 times faster than the node's 128 cores at 10 thousand
  elements and 1.6 times at 5 million, the largest box both ran.
- **The gravity stage.** FemoraX balances the box under its weight by dynamic
  relaxation (about 3,900 pseudo steps), which costs about as much as the
  2 s of shaking. OpenSees solves it with a direct solver: on 288,600 equations
  `ProfileSPD` took 33 minutes and `UmfPack` stopped with an error, so OpenSees
  was not run on the larger boxes.
- **Memory.** FemoraX needs 6.3 GB per million elements of this model
  (`SSPbrick`, 20 yield surfaces, its geometry cached): the A100's 40 GB holds
  about 6 million elements, so the 10-million-element box ran on the CPUs only
  (63 GB); OpenSees used 10.8 GB for 102,400.

How each number was made:

| | |
|---|---|
| **Node** | Lonestar6 `gpu-a100`: 2 × AMD EPYC 7763 (128 cores), 256 GB; NVIDIA A100-PCIE-40GB |
| **FemoraX** | GCC 13.2, Kokkos 5.1.0 with OpenMP (128 threads, `OMP_PROC_BIND=spread`) or CUDA 12.8; the force kernel chosen by its auto-tune; one process |
| **OpenSees** | 3.8.0 at commit 955ceb0, GCC 13.2 with MKL, one process on one core |
| **Model files** | `make_box.py box.femorax.h5 --n N N 100`; `make_box_tcl.py box.tcl --n N N 100 --dt 9.1954e-4` |
| **Runs** | `femorax run box.femorax.h5`; `OpenSees box.tcl`; times from each program's own report |

## Many nodes (Vista)

The weak and strong scaling runs on Vista's Grace-Hopper (`gh`, one H200 a
node) and Grace-Grace (`gg`, 144 cores a node) nodes, up to 500 million
elements, are to come.
