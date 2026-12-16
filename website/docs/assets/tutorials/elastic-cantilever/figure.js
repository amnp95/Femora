const root = document.documentElement;

function resolveSiteTheme() {
  try {
    return window.parent.document.body.dataset.mdColorScheme === "slate"
      ? "dark"
      : "light";
  } catch (_error) {
    return window.matchMedia("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light";
  }
}

function applySiteTheme() {
  root.dataset.theme = resolveSiteTheme();
}

window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", applySiteTheme);

try {
  const observer = new MutationObserver(applySiteTheme);
  observer.observe(window.parent.document.body, {
    attributes: true,
    attributeFilter: ["data-md-color-scheme"],
  });
} catch (_error) {
  // A standalone figure follows the operating-system preference.
}

applySiteTheme();

const step = document.querySelector("#step");
const nodes = document.querySelectorAll("circle");
const arrow = document.querySelector("#arrow");

function drawBeam() {
  const factor = Number(step.value) / 10;
  const drop = 80 * factor;
  // The normalized Euler–Bernoulli curve is r²(3 − r)/2, with r = x/L.
  document.querySelector("#curve").setAttribute("d",
    `M64 76C230.667 76 397.333 ${76 + drop / 2} 564 ${76 + drop}`);
  nodes.forEach((node, index) => {
    const r = index / (nodes.length - 1);
    node.setAttribute("cy", 76 + drop * r * r * (3 - r) / 2);
  });
  arrow.setAttribute("transform", `translate(564 ${76 + drop})`);
  arrow.style.visibility = factor ? "visible" : "hidden";
  const displacement = (-0.8 * factor).toFixed(3).replace("-", "−");
  document.querySelector("#reading").value =
    `${step.value} / 10 · ${factor.toFixed(2)} kN ↓ · ${displacement} mm`;
}

step.addEventListener("input", drawBeam);
drawBeam();
