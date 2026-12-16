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

## One node (Vista)

The same box on one of Vista's Grace-Hopper (`gh`) nodes, run as the scaling
jobs below run it: the builds the jobs use, one process, `femorax run
--distributed`, and 1 s of shaking (1,120 steps) instead of 2 s. FemoraX only;
OpenSees and OpenSeesMP on this node are in the next section. The node has
one GH200: a Grace CPU of 72 cores and an H200 GPU with 96 GB. `stdBrick`, with
eight integration points, needs about five times the memory of `SSPbrick` per
element (34 KB against 6.3 KB), so its box has 2 million elements. The raw
measurements are in
[`performance-vista-onenode.csv`](../assets/verification/performance-vista-onenode.csv).

| Box | Device | Gravity (s) | Shaking step (ms) | Whole run (s) | Memory (GB) |
|---|---|---:|---:|---:|---:|
| 9,985,600 `SSPbrick` | one H200 | 405.8 | 232.1 | 930.2 | 63.0 |
| 9,985,600 `SSPbrick` | 72 Grace cores | 1,045.4 | 446.8 | 1,956.6 | 63.0 |
| 1,988,100 `stdBrick` | one H200 | 220.3 | 80.2 | 323.1 | 67.8 |
| 1,988,100 `stdBrick` | 72 Grace cores | 1,122.8 | 360.3 | 1,802.5 | 67.8 |

What the measurements show:

- **The GPU against the CPU of the same node.** The H200 takes a shaking step
  1.9 times faster than the node's 72 Grace cores with `SSPbrick` and 4.5
  times faster with `stdBrick`, whose eight points per element give the GPU
  more work per element to spread.
- **The H200 against the A100.** The 10-million-element box that did not fit
  on Lonestar6's A100 fits on the H200 (63 of 101.5 GB free). Per million
  elements, a step costs 23.2 ms on the H200 and 35.7 ms on the A100 (at 5
  million elements).
- **The start of the explicit stage.** Before the first step FemoraX computes
  each element's stable step and, for the periodic re-check as the sand
  stiffens, reference eigenvalues of every `SSPbrick` element. On the H200 this
  takes about 25 s per million elements (248 s of the 930 s), about as long
  as on 120 of Lonestar6's EPYC cores (232 s for the same box); `stdBrick`
  needs no such table (9 s).

How each number was made:

| | |
|---|---|
| **Node** | Vista `gh`: one NVIDIA GH200 (Grace CPU, 72 cores, about 120 GB; H200 GPU, 96 GB) |
| **FemoraX** | commit 7363e22; GCC 13.2, Kokkos 5.1.0 with CUDA 12.6 (8 host threads) or with OpenMP (72 threads, `OMP_PROC_BIND=spread`); Open MPI 5.0.5, parallel HDF5 1.14.6; the force kernel chosen by its auto-tune; one process |
| **Model files** | `make_box.py box.femorax.h5 --n 316 316 100 --duration 1.0`, and `--n 141 141 100 --element stdBrick` |
| **Runs** | `mpiexec -n 1 femorax run box.femorax.h5 --distributed`; times from FemoraX's own report |

## OpenSees, OpenSeesMP and FemoraX on one node (Vista)

The Lonestar6 boxes (10,000 and 102,400 elements, 2 s of shaking) on one
Vista `gh` node, in OpenSees on one Grace core, OpenSeesMP on 8 processes and
on 72 (every core of the node), and FemoraX on the 72 cores and on the H200.
OpenSeesMP's script cuts the box into blocks of element columns, one per
process (`make_box_tcl.py --parts PX PY`); its gravity stage uses the parallel
profile solver (`system ParallelProfileSPD`: `system Mumps` crashed inside
MUMPS in this build, on one process too) and its shaking the parallel diagonal
system (`system MPIDiagonal`). The programs compute the same motion: on the
10,000-element box OpenSeesMP follows OpenSees within $2 \times 10^{-6}$ of the
peak displacement (the gravity solves' tolerance), and on the 102,400-element
box OpenSeesMP and FemoraX give the top's peak displacement (0.297 m), its
final sideways displacement (0.236 m) and the settlement (0.494 m) to four
digits. The raw measurements are in
[`performance-vista-opensees.csv`](../assets/verification/performance-vista-opensees.csv).

Time of one shaking step, in milliseconds:

| Elements | OpenSees, one core | OpenSeesMP, 8 processes | OpenSeesMP, 72 processes | FemoraX, 72 cores | FemoraX, one H200 |
|---:|---:|---:|---:|---:|---:|
| 10,000 | 66.6 | 10.5 | 3.20 | 0.483 | 0.429 |
| 102,400 | | 103.6 | 32.2 | 5.31 | 2.31 |

The gravity stage and the whole run, in seconds:

| Elements | OpenSees, one core | OpenSeesMP, 8 processes | OpenSeesMP, 72 processes | FemoraX, 72 cores | FemoraX, one H200 |
|---:|---:|---:|---:|---:|---:|
| 10,000 | 1.0 / 146 | 1.0 / 25 | 1.2 / 11 | 0.7 / 2.5 | 1.2 / 3.3 |
| 102,400 | | 1,413 / 1,639 | 1,442 / 1,515 | 16.5 / 33.2 | 4.7 / 13.0 |

What the measurements show:

- **A step of the shaking on the same cores.** At 102,400 elements OpenSeesMP
  takes 32.2 ms a step on the node's 72 cores, FemoraX 5.3 ms on the same
  cores (6.1 times less) and 2.3 ms on the H200 (14 times less). At 10,000
  elements the ratios are 6.6 and 7.5.
- **OpenSeesMP's own scaling.** On the 10,000-element box its step falls from
  66.6 ms on one core to 10.5 ms on 8 processes (6.3 times) and 3.2 ms on 72
  (21 times); on the 102,400-element box from 103.6 ms on 8 processes to
  32.2 ms on 72 (3.2 times for 9 times the processes). FemoraX's advantage on
  the same cores is the work of a step itself.
- **The gravity stage.** OpenSeesMP solves it with a direct solver whose
  matrix gathers on the first process (8.7 GB there, against under 0.5 GB on
  each of the others): 1,442 s on 72 processes for 288,600 equations, 95 % of
  the run, and 1,413 s on 8: more processes do not shorten it. FemoraX
  balances the box by dynamic relaxation in 16.5 s on the same cores and 4.7 s
  on the H200. The direct solve's cost grows much faster than
  the model, which is why OpenSees was not run on the larger boxes.
- **A Grace core against an EPYC core.** OpenSees takes a step of the
  10,000-element box in 66.6 ms on a Grace core and 107 ms on Lonestar6's
  EPYC core (different builds: GCC 14.2 with NVPL here, GCC 13.2 with MKL
  there).

How each number was made:

| | |
|---|---|
| **Node** | Vista `gh`: one NVIDIA GH200 (Grace CPU, 72 cores, about 120 GB; H200 GPU, 96 GB) |
| **OpenSees** | 3.8.0 at commit 93f7e8e (the OpenSees module of the group's Vista installation), GCC 14.2 with NVPL, Open MPI 5.0.5; `OpenSees box.tcl` on one core; `mpirun -np N --map-by core --bind-to core OpenSeesMP box.tcl` |
| **FemoraX** | commit 7363e22, the builds and settings of "One node (Vista)" above; `mpiexec -n 1 femorax run box.femorax.h5 --distributed` |
| **Model files** | `make_box.py box.femorax.h5 --n N N 100`; `make_box_tcl.py box.tcl --n N N 100 --dt 9.1954e-4 [--parts 4 2 \| --parts 9 8]` (FemoraX commit 2fb2418 for `--parts`) |
| **Times** | gravity and shaking from each program's own report; the whole run from the driver's clock (OpenSees: model definition and MPI start included) |

## Many nodes (Vista)

The box of "One node (Vista)", 1 s of shaking, on Vista's Grace-Hopper (`gh`,
one H200 a node) and Grace-Grace (`gg`, two Grace CPUs, 144 cores a node)
nodes, one process a node, `femorax run --distributed` (each process reads,
cuts and numbers its own part of the model). Weak scaling keeps the elements
per node fixed (10 million on a `gh` node, 25 million on a `gg` node), so the
ideal is a flat line; strong scaling runs one box of 500 million elements on
more nodes, so the ideal halves the step with twice the nodes. Every run is
the whole analysis: gravity at rest, the switch to plastic, then shaking that
yields every element. The raw measurements are in
[`performance-vista-scaling.csv`](../assets/verification/performance-vista-scaling.csv)
(17 jobs, 143 node-hours).

![Weak scaling on gh and gg nodes, and strong scaling of 500 million elements](../assets/verification/performance-vista-scaling.png)

| Run | Partition | Nodes | Elements | Shaking step (ms) | Efficiency or speed-up | Node-hours per simulated second |
|---|---|---:|---:|---:|---:|---:|
| weak | gh | 1 | 9,985,600 | 232.0 | 1.00 | 0.07 |
| weak | gh | 2 | 19,980,900 | 237.4 | 0.98 | 0.15 |
| weak | gh | 4 | 39,942,400 | 242.1 | 0.96 | 0.30 |
| weak | gh | 8 | 79,923,600 | 243.1 | 0.95 | 0.61 |
| weak | gh | 16 | 160,022,500 | 248.0 | 0.94 | 1.23 |
| weak | gh | 32 | 320,052,100 | 248.4 | 0.93 | 2.47 |
| weak | gg | 1 | 25,000,000 | 567.5 | 1.00 | 0.18 |
| weak | gg | 2 | 49,984,900 | 623.5 | 0.91 | 0.39 |
| weak | gg | 4 | 100,000,000 | 557.8 | 1.02 | 0.69 |
| weak | gg | 8 | 199,939,600 | 630.3 | 0.90 | 1.57 |
| weak | gg | 16 | 400,000,000 | 586.3 | 0.97 | 2.92 |
| strong | gh | 50 | 499,969,600 | 250.3 | the base | 3.89 |
| strong | gh | 64 | 499,969,600 | 194.5 | 1.29 for 1.28 x the nodes | 3.87 |
| strong | gg | 20 | 499,969,600 | 703.0 | the base | 4.37 |
| strong | gg | 32 | 499,969,600 | 410.7 | 1.71 for 1.60 x the nodes | 4.09 |
| stdBrick | gh | 64 | 127,916,100 | 83.1 |  | 1.66 |
| stdBrick | gg | 32 | 160,022,500 | 616.8 |  | 6.14 |

The largest runs, from the start of the program to its end:

| Run | Nodes | Elements a node | Memory a node (GB) | Gravity (s) | Shaking step (ms) | Whole run (min) | Job node-hours |
|---|---:|---:|---:|---:|---:|---:|---:|
| SSPbrick, gh | 64 | 7.8 million | 49 | 289 | 194.5 | 11.9 | 14.3 |
| SSPbrick, gh | 50 | 10.0 million | 63 | 415 | 250.3 | 16.1 | 15.0 |
| SSPbrick, gg | 32 | 15.6 million | 99 | 1,114 | 410.7 | 32.0 | 18.5 |
| SSPbrick, gg | 20 | 25.0 million | 158 | 1,506 | 703.0 | 47.3 | 17.0 |
| stdBrick, gh | 64 | 2.0 million | 68 | 198 | 83.1 | 5.1 | 6.1 |
| stdBrick, gg | 32 | 5.0 million | 171 | 1,892 | 616.8 | 52.9 | 28.7 |

What the measurements show:

- **Weak scaling holds.** A model 32 times larger takes a step 7 % longer on
  32 H200s than one model on one (efficiency 0.93 at 320 million elements);
  on the Grace nodes the efficiency is 0.97 at 16 nodes (400 million), with
  a scatter of up to 13 % from job to job (the 2- and 8-node runs slower in
  gravity and shaking alike, with balanced cuts).
- **Strong scaling of half a billion elements is ideal.** From 50 to 64 `gh`
  nodes the step falls 1.29 times for 1.28 times the nodes. From 20 to 32 `gg`
  nodes it falls 1.71 times for 1.60 times the nodes: the 20-node run was
  12 to 24 % slower per step than the weak runs with the same 25 million elements a
  node, with border sizes like theirs (at most 212,000 border nodes a piece,
  202,000 on 16 nodes), so its own nodes, not the cut, are the likely cause.
- **Half a billion fully plastic elements in 12 minutes.** On 64 H200s the
  whole run (setup, gravity, the switch to plastic and 1 s of shaking) took
  11.9 minutes; on 32 Grace nodes 32 minutes. The 64 H200s update 2.6 billion
  plastic elements a second.
- **GPU against CPU, SSPbrick: the same cost per node, twice the speed per
  job.** A `gh` node and a `gg` node do about the same work per step (24.8
  and 23.5 ms per million elements at the largest weak sizes), so the 500-million
  box costs about the same node-hours per simulated second (3.9 on 50 or 64
  `gh` nodes, 4.1 on 32 `gg` nodes); a `gg` node holds 2.5 times the
  elements, an H200 job finishes in less time on more nodes.
- **GPU against CPU, stdBrick: the GPU three times cheaper.** The fully
  integrated brick (8 Gauss points, about 34 KB of state an element) does
  more arithmetic per byte, which favours the GPU: 13 node-hours per
  simulated second per billion elements on `gh` nodes against 38 on `gg`
  nodes. The largest stdBrick models one job holds with the geometry cache
  kept are 2 million elements per H200 (128 million on 64 nodes: 5 minutes)
  and 5 million per `gg` node (160 million on 32 nodes: 53 minutes); the
  estimates of 200 and 250 million before the jobs assumed 27 KB per element.
- **OpenSees and OpenSeesMP** were measured on one node (above): their
  gravity, a direct solve on one process, took 24 minutes at 102,400
  elements, so they were not run at these sizes.
- **Energy:** each job's energy from Slurm's accounting is in the CSV
  (`energy_mj`); the power it gives per node scatters from 310 to 570 W
  between similar jobs, so it is not compared here.
