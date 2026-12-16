// Iframes do not inherit Material's palette; follow the same-origin parent.
export function followTheme(view = {}) {
  const systemTheme = matchMedia('(prefers-color-scheme: dark)');
  let parentBody = null;
  try { if (window.parent !== window) parentBody = window.parent.document.body; } catch {}
  function update() {
    const scheme = parentBody?.getAttribute('data-md-color-scheme');
    const dark = scheme ? scheme === 'slate' : systemTheme.matches;
    const parentStyle = parentBody ? getComputedStyle(parentBody) : null;
    const background = parentStyle?.getPropertyValue('--md-default-bg-color').trim() || (dark ? '#1e2129' : '#f4f3ef');
    const foreground = parentStyle?.getPropertyValue('--md-default-fg-color').trim() || (dark ? '#e5e7eb' : '#243b43');
    document.documentElement.style.setProperty('--viewer-bg', background);
    document.documentElement.style.setProperty('--viewer-fg', foreground);
    document.documentElement.style.setProperty('--viewer-halo', background);
    document.documentElement.style.colorScheme = dark ? 'dark' : 'light';
    view.setTheme?.({background, foreground, dark});
  }
  if (parentBody) new MutationObserver(update).observe(parentBody, {
    attributes:true, attributeFilter:['data-md-color-scheme', 'style', 'class']
  });
  systemTheme.addEventListener('change', update);
  update();
}
