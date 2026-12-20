// Local section axes are y (right) and z (up). Geometry is in millimetres.
class FiberSection extends HTMLElement {
  async connectedCallback() {
    if (this.shadowRoot) return;
    const root = this.attachShadow({mode: "open"});
    root.append(document.createElement("slot"));
    try {
      const url = new URL(this.getAttribute("src"), document.baseURI);
      if (url.origin !== location.origin) throw Error("Expected a local section");
      const response = await fetch(url);
      if (!response.ok) throw Error(response.statusText);
      this.draw(root, (await response.json()).section);
    } catch (error) {
      console.error("Cannot display fiber section", error);
    }
  }

  draw(root, {patches, bars}) {
    root.innerHTML = `
      <style>
        :host {display:block; max-width:580px; margin:1.3rem auto; font:14px/1.45 system-ui,sans-serif}
        figure {margin:0; display:grid; grid-template-columns: minmax(0, 1.55fr) minmax(145px, 1fr);
                align-items:center; gap:5%}
        svg {width:100%; overflow:visible}
        text {fill:currentColor; text-anchor:middle; font-size:24px}
        .core {fill:#428787; --swatch:#428787}
        .cover {fill:#dec39e; --swatch:#dec39e}
        .steel {fill:#a63f22; --swatch:#a63f22}
        rect {stroke:var(--md-default-bg-color, white); stroke-width:1.4}
        circle {stroke:#fff7ea; stroke-width:3}
        .muted {opacity:.13}
        button {display:flex; align-items:center; gap:.6em; text-align:left; width:100%;
                font:inherit; color:inherit; cursor:pointer; border:1px solid transparent;
                background:transparent; border-radius:7px; padding:.5em; margin:.25em 0}
        button::before {content:""; background:var(--swatch); width:.95em; height:.95em; border-radius:2px}
        button.steel::before {border-radius:50%}
        button:is(:hover,[aria-pressed=true]) {background:color-mix(in srgb,currentColor 7%,transparent)}
        button[aria-pressed=true] {border-color:var(--swatch)}
        output {display:block; font-variant-numeric:tabular-nums; padding:.5em; min-height:3em}
        @media(max-width:460px) {
          figure {display:block} svg {display:block; max-width:270px; margin:auto}
          .keys {display:flex; justify-content:center} button {width:auto} output {text-align:center}
        }
      </style>
      <figure>
        <svg role="img" aria-label="Fiber section in local y and z coordinates"></svg>
        <figcaption><div class="keys"></div><output></output></figcaption>
      </figure>`;
    const svg = root.querySelector("svg");
    const keys = root.querySelector(".keys");
    const info = root.querySelector("output");
    const make = (tag, attrs) => {
      const node = document.createElementNS(svg.namespaceURI, tag);
      for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
      svg.append(node);
      return node;
    };
    const y0 = Math.min(...patches.map(p => p.bounds[0]));
    const y1 = Math.max(...patches.map(p => p.bounds[2]));
    const z0 = Math.min(...patches.map(p => p.bounds[1]));
    const z1 = Math.max(...patches.map(p => p.bounds[3]));
    const width = y1 - y0, height = z1 - z0;
    svg.setAttribute("viewBox", [y0-56, -z1-8, width+64, height+64].join(" "));
    make("text", {x:(y0+y1)/2, y:40-z0}).textContent = "y · " + width + " mm";
    make("text", {transform:"translate(" + (y0-23) + " " + (-(z0+z1)/2) + ") rotate(-90)"})
      .textContent = "z · " + height + " mm";

    const parts = new Map();
    function fiber(material, tag, attrs, area) {
      if (!parts.has(material)) parts.set(material, {nodes:[], area:0});
      const part = parts.get(material);
      part.nodes.push(make(tag, {...attrs, class:material}));
      part.area += area;
    }
    for (const {material, bounds:[left, bottom, right, top], ny, nz} of patches) {
      const dy = (right-left)/ny, dz = (top-bottom)/nz;
      for (let i=0; i<ny; i++) for (let j=0; j<nz; j++) {
        fiber(material, "rect", {x:left+i*dy, y:-top+j*dz, width:dy, height:dz}, dy*dz);
      }
    }
    for (const [y,z,area] of bars) {
      fiber("steel", "circle", {cx:y, cy:-z, r:Math.sqrt(area/Math.PI)}, area);
    }
    let selected = null;
    function highlight(name) {
      for (const [key, part] of parts) {
        part.button.setAttribute("aria-pressed", String(key === name));
        for (const node of part.nodes) node.classList.toggle("muted", !!name && key !== name);
      }
      const part = parts.get(name);
      info.textContent = part
        ? part.nodes.length + (name === "steel" ? " bars" : " fibers") + " · " +
          Math.round(part.area).toLocaleString("en-US") + " mm²"
        : "Select a material to see its area.";
    }
    for (const [key, part] of parts) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = key;
      button.textContent = key[0].toUpperCase() + key.slice(1);
      part.button = button;
      button.onclick = () => {
        selected = selected === key ? null : key;
        highlight(selected);
      };
      keys.append(button);
    }
    highlight(null);
  }
}
customElements.define("fiber-section", FiberSection);
