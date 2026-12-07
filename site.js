// Tabs, the day and night switch, and the research overview figure.
// The page works without this file: every section shows, one after another.
(() => {
  const root = document.documentElement;
  const calm = matchMedia('(prefers-reduced-motion: reduce)');

  // ---- theme: "auto" follows the system; the button steps auto, light, dark
  const night = document.getElementById('night');
  const button = document.querySelector('.theme');
  const label = button && button.querySelector('.theme-label');
  const media = { auto: '(prefers-color-scheme: dark)', light: 'not all', dark: 'all' };
  const names = { auto: 'Auto', light: 'Day', dark: 'Night' };
  let pref = root.dataset.pref in media ? root.dataset.pref : 'auto';

  function paint() {
    night.media = media[pref];
    root.dataset.pref = pref;
    if (label) label.textContent = names[pref];
    if (button) button.setAttribute('aria-label', `Theme: ${names[pref]}. Click to change.`);
  }
  if (button) {
    button.addEventListener('click', () => {
      pref = { auto: 'light', light: 'dark', dark: 'auto' }[pref];
      try {
        if (pref === 'auto') localStorage.removeItem('theme');
        else localStorage.setItem('theme', pref);
      } catch (e) { /* private mode: the choice lasts until the page closes */ }
      paint();
    });
  }
  paint();

  // ---- tabs: the address after # names the section on show
  const sections = [...document.querySelectorAll('main > .panel')].map((s) => s.id);
  const tabs = [...document.querySelectorAll('.tabs a')];

  function show(id, moved) {
    if (!sections.includes(id)) id = sections[0];
    const swap = () => {
      root.dataset.tab = id;
      tabs.forEach((a) => {
        if (a.getAttribute('href') === '#' + id) a.setAttribute('aria-current', 'page');
        else a.removeAttribute('aria-current');
      });
    };
    if (moved && document.startViewTransition && !calm.matches) document.startViewTransition(swap);
    else swap();
    if (moved) scrollTo(0, 0);
  }
  addEventListener('hashchange', () => show(location.hash.slice(1), true));
  show(location.hash.slice(1), false);

  // ---- the figure: four layers over the same cells, each seen through a slanted band
  const lens = document.getElementById('lens');
  if (!lens) return;
  const view = lens.querySelector('.lens-view');
  const steps = [...lens.querySelectorAll('.lens-steps button')];
  const notes = [...lens.querySelectorAll('[data-for]')];
  // where the three cuts between the four bands sit, in percent of the width
  const cuts = { all: [25, 50, 75], 0: [76, 84, 92], 1: [8, 84, 92], 2: [8, 16, 92], 3: [8, 16, 24] };
  let open = 'all';

  function set(k) {
    open = k;
    cuts[k].forEach((v, i) => view.style.setProperty('--b' + (i + 1), v + '%'));
    steps.forEach((b, i) => b.setAttribute('aria-pressed', String(i === k)));
    notes.forEach((el) => { el.hidden = el.dataset.for !== String(k); });
  }
  steps.forEach((b, i) => b.addEventListener('click', () => set(open === i ? 'all' : i)));
  view.addEventListener('click', (e) => {
    const box = view.getBoundingClientRect();
    const x = ((e.clientX - box.left) / box.width) * 100;
    const down = (e.clientY - box.top) / box.height;
    const slant = parseFloat(getComputedStyle(view).getPropertyValue('--slant')) || 0;
    const k = cuts[open].filter((b) => x > b + slant * (1 - 2 * down)).length;
    set(open === k ? 'all' : k);
  });

  // on arrival the stain covers the picture, then the other three bands slide in
  // (style.css holds the bands at the right edge until the view is "ready")
  if (calm.matches) view.classList.add('ready');
  else setTimeout(() => view.classList.add('ready'), 350);
})();
