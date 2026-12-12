(() => {
  const comparison = document.querySelector("details#comparison");
  if (!comparison) return;

  function openFromLink() {
    if (location.hash === "#comparison") {
      comparison.open = true;
      comparison.scrollIntoView();
    }
  }

  window.addEventListener("hashchange", openFromLink);
  openFromLink();
})();
