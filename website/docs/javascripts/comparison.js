(() => {
  // Keep ordinary image links usable without JavaScript. Only an open
  // comparison needs the full-resolution figures.
  const comparison = document.querySelector("details#comparison");
  if (!comparison) return;

  function showFigures() {
    if (!comparison.open) return;
    for (const link of comparison.querySelectorAll("a.comparison-figure")) {
      const image = document.createElement("img");
      image.alt = link.textContent.trim();
      image.src = link.href;
      link.replaceChildren(image);
      link.classList.remove("comparison-figure");
    }
  }

  function openFromLink() {
    if (location.hash === "#comparison") {
      comparison.open = true;
      comparison.scrollIntoView();
    }
    showFigures();
  }

  comparison.addEventListener("toggle", showFigures);
  window.addEventListener("hashchange", openFromLink);
  openFromLink();
})();
