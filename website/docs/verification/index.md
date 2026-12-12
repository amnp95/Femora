---
title: Verification Gallery
icon: material/check-decagram-outline
---

# Verification: OpenSees and FemoraX

Start with the [elastic cantilever](../tutorials/elastic-cantilever.md). Running
`model.run()` uses the bundled FemoraX solver. You can export the same
model to Tcl for an independent OpenSees comparison. The examples below
show the recorded responses alongside analytical solutions where available.

??? example "Cantilever comparison on TACC"
    [View the original load–deflection plot](../assets/verification/elastic-cantilever.png).

    | Solver | Tip deflection (m) | Largest difference from $P L^3 / (3 E I)$ over the ten steps |
    |---|---|---|
    | OpenSees | $-8.000000002 \times 10^{-4}$ | $2.2 \times 10^{-15}$ |
    | FemoraX | $-8.000000002 \times 10^{-4}$ | $1.2 \times 10^{-15}$ |

Two comparisons appear where they differ:

- **The same procedure.** Both solvers run the same scheme at the same step, so
  they must agree to their solver tolerances.
- **Each solver's own default.** A purpose stage says what the stage is for and
  each solver decides how: for a dynamic stage OpenSees runs Newmark with Newton
  at the records' time step, FemoraX its explicit scheme at 0.9 of the stable
  step. The difference is the two schemes' time discretization.

Every page is backed by a test in FemoraX's suite that runs the same script, so
the numbers shown stay true. The scripts are in
[`examples/verification`](https://github.com/GeotechUW/Femora/tree/main/examples/verification).

<div class="learning-gallery">
  <a class="learning-card" href="../tutorials/elastic-cantilever/">
    <div class="learning-card__preview">
      <img src="../assets/verification/elastic-cantilever.png" alt="Tip load against tip deflection, OpenSees, FemoraX and the closed form">
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Verification 01</p>
      <h2>Elastic Cantilever</h2>
      <p>A tip load in ten static steps against Euler-Bernoulli's tip deflection.</p>
      <div class="learning-card__meta" aria-label="Verification metadata">
        <span>Closed form</span>
        <span>Static</span>
        <span>Beams</span>
      </div>
      <span class="learning-card__link">Open the comparison <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
  <a class="learning-card" href="layered-elastic-soil-column/">
    <div class="learning-card__preview">
      <img src="../assets/verification/layered-elastic-soil-column-same-procedure.png" alt="Transfer functions of the layered column, OpenSees, FemoraX and analytical">
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Verification 02</p>
      <h2>Layered Elastic Soil Column</h2>
      <p>A frequency sweep through five elastic layers against the analytical transfer function.</p>
      <div class="learning-card__meta" aria-label="Verification metadata">
        <span>Analytical</span>
        <span>Dynamic</span>
        <span>Site response</span>
      </div>
      <span class="learning-card__link">Open the comparison <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
  <a class="learning-card" href="nonlinear-layered-soil-column/">
    <div class="learning-card__preview">
      <img src="../assets/verification/nonlinear-soil-column-loop-same-procedure.png" alt="Stress-strain loops of the loose sand, OpenSees and FemoraX">
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Verification 03</p>
      <h2>Nonlinear Layered Soil Column</h2>
      <p>Three sands under a frequency sweep: surface motion and the loose sand's loops.</p>
      <div class="learning-card__meta" aria-label="Verification metadata">
        <span>Multi-yield sand</span>
        <span>Dynamic</span>
        <span>Site response</span>
      </div>
      <span class="learning-card__link">Open the comparison <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
  <a class="learning-card" href="braced-frame/">
    <div class="learning-card__preview">
      <img src="../assets/verification/braced-frame-earthquake.png" alt="Roof displacement of the braced frame under the Kobe record, OpenSees and FemoraX">
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Verification 04</p>
      <h2>Steel Braced Frame</h2>
      <p>Femora's five-storey braced frame: gravity, then the Kobe record or a pushover.</p>
      <div class="learning-card__meta" aria-label="Verification metadata">
        <span>Fiber beams</span>
        <span>Dynamic and static</span>
        <span>Buildings</span>
      </div>
      <span class="learning-card__link">Open the comparison <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
  <a class="learning-card" href="rc-fiber-column/">
    <div class="learning-card__preview">
      <img src="../assets/verification/rc-fiber-column.png" alt="Base shear against top displacement of the RC column, OpenSees and FemoraX">
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Verification 05</p>
      <h2>RC Fiber Column</h2>
      <p>A concrete column under axial load and lateral load cycles.</p>
      <div class="learning-card__meta" aria-label="Verification metadata">
        <span>Concrete02 and Steel01</span>
        <span>Static</span>
        <span>Fiber sections</span>
      </div>
      <span class="learning-card__link">Open the comparison <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
  <a class="learning-card" href="staged-construction/">
    <div class="learning-card__preview">
      <img src="../assets/verification/staged-construction.png" alt="Settlement of a fill built in lifts, FemoraX and the closed form">
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Verification 06</p>
      <h2>Staged Construction</h2>
      <p>A fill built in four lifts against the closed form (FemoraX only).</p>
      <div class="learning-card__meta" aria-label="Verification metadata">
        <span>Closed form</span>
        <span>Activation</span>
        <span>Staged</span>
      </div>
      <span class="learning-card__link">Open the comparison <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
  <a class="learning-card" href="uniform-damping/">
    <div class="learning-card__preview">
      <img src="../assets/verification/uniform-damping-10hz.png" alt="Free vibration of a 10 Hz oscillator with Uniform damping, OpenSees and FemoraX">
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Verification 07</p>
      <h2>Uniform Damping</h2>
      <p>Two oscillators at 1 and 10 Hz: OpenSees' filter fit and FemoraX's.</p>
      <div class="learning-card__meta" aria-label="Verification metadata">
        <span>Damping</span>
        <span>Free vibration</span>
        <span>Beams</span>
      </div>
      <span class="learning-card__link">Open the comparison <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
  <a class="learning-card" href="laterally-loaded-pile/">
    <div class="learning-card__preview">
      <img src="../assets/verification/laterally-loaded-pile.png" alt="Displacement and bending moment along a laterally loaded pile, OpenSees at four penalties and FemoraX">
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Verification 08</p>
      <h2>Laterally Loaded Pile</h2>
      <p>The embedded beam interface: OpenSees' penalty approaching FemoraX's exact tie.</p>
      <div class="learning-card__meta" aria-label="Verification metadata">
        <span>Soil-structure</span>
        <span>Embedded beam</span>
        <span>Static</span>
      </div>
      <span class="learning-card__link">Open the comparison <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
  <a class="learning-card" href="drm-box/">
    <div class="learning-card__preview">
      <img src="../assets/verification/drm-box.png" alt="Surface acceleration of a soil box driven by the Domain Reduction Method, OpenSees, FemoraX and the free field">
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Verification 09</p>
      <h2>DRM Box</h2>
      <p>A soil box driven by an H5DRM free field follows the free field in both programs.</p>
      <div class="learning-card__meta" aria-label="Verification metadata">
        <span>Soil</span>
        <span>H5DRM</span>
        <span>Wave propagation</span>
      </div>
      <span class="learning-card__link">Open the comparison <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
  <a class="learning-card" href="performance-and-scaling/">
    <div class="learning-card__preview">
      <img src="../assets/verification/performance-lonestar6.png" alt="Time of a shaking step against the number of elements, OpenSees on one core and FemoraX on 128 CPU cores and on one A100">
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Performance</p>
      <h2>Performance and Scaling</h2>
      <p>A fully plastic sand box in both programs: the time of a step from 10 thousand to millions of elements.</p>
      <div class="learning-card__meta" aria-label="Verification metadata">
        <span>Soil</span>
        <span>Explicit</span>
        <span>GPU and CPU</span>
      </div>
      <span class="learning-card__link">Open the measurements <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
</div>
