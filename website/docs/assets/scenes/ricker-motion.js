// Laminar constraints give every node at a given elevation the same translation.
export async function attachMotion(cells, render) {
  const response = await fetch(new URL('../examples/deconvolved-ricker-site-response/wave.json', import.meta.url));
  if (!response.ok) throw new Error('Missing Ricker displacement histories');
  const {wave:{time, dx}} = await response.json();
  const controls = document.createElement('div');
  controls.className = 'column-playback';
  controls.innerHTML = `
    <div><button type="button">Play</button><output></output></div>
    <input type="range" aria-label="Time in the Ricker response" min="0" max="${time.length-1}" value="0">
    <label>Deformation <output></output>
      <input type="range" aria-label="Deformation scale" min="0" max="300" value="150">
    </label>`;
  document.querySelector('.mesh-controls').append(controls);
  const [slider, scale] = controls.querySelectorAll('input');
  const [clock, factor] = controls.querySelectorAll('output');
  const button = controls.querySelector('button');

  function draw() {
    const index = Number(slider.value);
    clock.textContent = time[index].toFixed(3) + ' s';
    factor.textContent = scale.value + '×';
    cells.forEach((cell, i) => {
      const lower = scale.value * dx[index][i];
      const upper = scale.value * dx[index][i+1];
      // Shear each unit brick so both end faces follow the recorded levels.
      cell.matrixAutoUpdate = false;
      cell.updateMatrix();
      cell.matrix.elements[8] = upper - lower;
      cell.matrix.elements[12] += (upper + lower) / 2;
    });
    render();
  }

  let timer;
  function pause() {
    clearInterval(timer);
    timer = null;
    button.textContent = 'Play';
  }
  button.onclick = () => {
    if (timer) return pause();
    if (slider.value === slider.max) slider.value = 0;
    button.textContent = 'Pause';
    timer = setInterval(() => {
      slider.stepUp();
      draw();
      if (slider.value === slider.max) pause();
    }, 24);
  };
  window.addEventListener('pagehide', pause);
  slider.oninput = () => { pause(); draw(); };
  scale.oninput = draw;
  draw();
}
