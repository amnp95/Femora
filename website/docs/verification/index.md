---
title: Verification Gallery
icon: material/check-decagram-outline
---

# Verification: OpenSees and FemoraX

Femora writes one model for two solvers: OpenSees, through its Tcl export
(`model.export_to_tcl`), and FemoraX, a GPU-native solver, through its model
file (`model.export`). Each page here builds one model with purpose stages
(`model.analysis.gravity`, `static`, `dynamic`), runs both solvers on it, and
overlays their results, with a closed-form or analytical solution where one
exists.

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
  <a class="learning-card" href="elastic-cantilever/">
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
</div>
