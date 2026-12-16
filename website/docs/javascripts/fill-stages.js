// Keep the mesh and the settlement profile on the same recorded lift.
customElements.define("fill-stages", class extends HTMLElement {
  connectedCallback() {
    const slider = this.querySelector("input");
    const label = this.querySelector("output");
    slider.oninput = () => {
      const current = this.querySelector("femora-plot");
      const next = current.cloneNode(false);
      next.setAttribute("name", "lift" + slider.value);
      next.textContent = "Settlement after lift " + slider.value;
      current.replaceWith(next);
      label.value = "Lift " + slider.value + " of " + slider.max;
    };
    slider.oninput();
  }
});
