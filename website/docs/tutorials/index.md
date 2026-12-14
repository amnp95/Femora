---
title: Tutorial Gallery
icon: material/view-grid-outline
---

# Tutorial Gallery

Start with an elastic beam, reverse the load on a steel bar, combine steel and concrete in a fiber section, then explore free vibration and wave propagation.

<link rel="stylesheet" href="../stylesheets/femora-plot.css">
<script type="module" src="../javascripts/femora-plot.js?v=2"></script>

<div class="learning-gallery">
  <a class="learning-card" href="elastic-cantilever/">
    <div class="learning-card__preview">
      <femora-plot preview src="../assets/tutorials/elastic-cantilever/results.json" name="shape">Cantilever deflection along the beam</femora-plot>
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Tutorial 01</p>
      <h2>Elastic Cantilever</h2>
      <p>Build, assemble, constrain, load, solve, and inspect a complete four-element beam model.</p>
      <div class="learning-card__meta" aria-label="Tutorial metadata">
        <span>Beginner</span>
        <span>Linear static</span>
        <span>Serial</span>
      </div>
      <span class="learning-card__link">Start tutorial <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
  <a class="learning-card" href="steel02/">
    <div class="learning-card__preview">
      <femora-plot preview src="../assets/tutorials/steel02/results.json" name="loop">Steel02 stress–strain loop</femora-plot>
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Tutorial 02</p>
      <h2>Cyclic Loading of Steel</h2>
      <p>Reverse the load on a steel bar and measure the strain that remains after unloading.</p>
      <div class="learning-card__meta" aria-label="Tutorial metadata">
        <span>Beginner</span>
        <span>Nonlinear static</span>
        <span>Steel02</span>
      </div>
      <span class="learning-card__link">Start tutorial <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
  <a class="learning-card" href="rc-fiber-column/">
    <div class="learning-card__preview">
      <femora-plot preview src="../assets/tutorials/rc-fiber-column/results.json" name="loop" series="Femora" decimals="2">Column hysteresis loop</femora-plot>
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Tutorial 03</p>
      <h2>Reinforced-Concrete Fiber Column</h2>
      <p>Build a fiber section and measure the permanent displacement left by two lateral load cycles.</p>
      <div class="learning-card__meta" aria-label="Tutorial metadata">
        <span>Intermediate</span>
        <span>Concrete02</span>
        <span>Steel01</span>
      </div>
      <span class="learning-card__link">Start tutorial <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
  <a class="learning-card" href="uniform-damping/">
    <div class="learning-card__preview">
      <femora-plot preview src="../assets/tutorials/uniform-damping/results.json" name="slow" series="Femora">Free vibration of the 1 Hz cantilever</femora-plot>
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Tutorial 04</p>
      <h2>Uniform Damping</h2>
      <p>Give two cantilevers the same base pulse and measure how much motion each loses per cycle.</p>
      <div class="learning-card__meta" aria-label="Tutorial metadata">
        <span>Intermediate</span>
        <span>Free vibration</span>
        <span>Damping</span>
      </div>
      <span class="learning-card__link">Start tutorial <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
  <a class="learning-card" href="drm-box/">
    <div class="learning-card__preview">
      <femora-plot preview src="../assets/tutorials/drm-box/results.json" name="acceleration" series="Femora">Surface acceleration from a Ricker pulse</femora-plot>
    </div>
    <div class="learning-card__body">
      <p class="learning-card__sequence">Tutorial 05</p>
      <h2>Introducing Seismic Waves with DRM</h2>
      <p>Send a wave through a soil box and check the surface motion against the free field.</p>
      <div class="learning-card__meta" aria-label="Tutorial metadata">
        <span>Intermediate</span>
        <span>Wave propagation</span>
        <span>H5DRM</span>
      </div>
      <span class="learning-card__link">Start tutorial <span aria-hidden="true">&rarr;</span></span>
    </div>
  </a>
</div>
