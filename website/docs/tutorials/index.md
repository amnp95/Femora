---
title: Tutorial Gallery
icon: material/view-grid-outline
---

# Tutorial Gallery

Start with an elastic beam, then explore how steel responds when you reverse the load.

<link rel="stylesheet" href="../stylesheets/femora-plot.css">
<script type="module" src="../javascripts/femora-plot.js"></script>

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
</div>
