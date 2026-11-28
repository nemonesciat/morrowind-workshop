// UI size: everything in the window bigger or smaller (Settings › Appearance, View › Size), for big screens at 100% in
// Windows and for small laptops (a tester at 2560×1080, 2026-11-28). Loaded before every other script; at the usual size
// it does nothing at all.
//
// The page is zoomed (html{zoom}). Edge then gives the mouse, getBoundingClientRect and the window's size in screen
// pixels but places things in page pixels, and vh/vw and @media widths go by the screen (measured in Edge 158). So, only
// when zoomed: those are given back in page pixels here, once for every page and window, and the style sheets' and
// style attributes' vh/vw become page-sized. The rest of the Workshop's code stays as it is.
const UI_SIZES = [[0.8, 'Smaller'], [0.9, 'A bit smaller'], [1, 'The usual'], [1.1, 'A bit bigger'], [1.25, 'Bigger'], [1.5, 'Much bigger'], [1.75, 'Very big'], [2, 'Twice']];
const UIZ = (() => {
  let z = 1;
  try { z = +localStorage.getItem('ws-uisize') || 1; } catch (e){}
  return UI_SIZES.some(([v]) => v === z) ? z : 1;
})();
function uiSizeSet(z){
  try { if (z === 1) localStorage.removeItem('ws-uisize'); else localStorage.setItem('ws-uisize', String(z)); } catch (e){}
  location.reload();             // (the page is laid out again at the new size; the mod's changes are kept by the Workshop)
}

if (UIZ !== 1) (function(z){
  const root = document.documentElement;
  root.style.zoom = z;
  const UNITS = ['vh', 'vw', 'vmin', 'vmax', 'dvh', 'dvw', 'svh', 'svw', 'lvh', 'lvw'];
  for (const u of UNITS) root.style.setProperty('--uz-' + u, `calc(1${u} / ${z})`);

  // ---- numbers the code reads: in page pixels
  // (the mouse's own events only: one a script makes is given in page pixels already)
  const getter = (obj, name, own) => {
    const d = Object.getOwnPropertyDescriptor(obj, name);
    if (!d || !d.get) return;
    Object.defineProperty(obj, name, {configurable: true, enumerable: d.enumerable, get(){ const v = d.get.call(this); return own(this) ? v / z : v; }});
  };
  for (const k of ['clientX', 'clientY', 'x', 'y', 'pageX', 'pageY', 'offsetX', 'offsetY']) getter(MouseEvent.prototype, k, e => e.isTrusted);
  if (typeof Touch !== 'undefined') for (const k of ['clientX', 'clientY', 'pageX', 'pageY']) getter(Touch.prototype, k, () => true);
  for (const k of ['innerWidth', 'innerHeight']){
    const d = Object.getOwnPropertyDescriptor(window, k) || Object.getOwnPropertyDescriptor(Window.prototype, k);
    if (d && d.get) Object.defineProperty(window, k, {configurable: true, enumerable: true, get(){ return d.get.call(window) / z; }});
  }
  { const d = Object.getOwnPropertyDescriptor(window, 'devicePixelRatio') || Object.getOwnPropertyDescriptor(Window.prototype, 'devicePixelRatio');
    // (canvases are sized in page pixels: as many backing pixels as the screen shows, so the map and 3D stay sharp)
    if (d && d.get) Object.defineProperty(window, 'devicePixelRatio', {configurable: true, enumerable: true, get(){ return d.get.call(window) * z; }}); }
  const rect = r => new DOMRect(r.x / z, r.y / z, r.width / z, r.height / z);
  for (const P of [Element.prototype, Range.prototype]){
    const gb = P.getBoundingClientRect, gc = P.getClientRects;
    P.getBoundingClientRect = function(){ return rect(gb.call(this)); };
    P.getClientRects = function(){ return Array.from(gc.call(this), rect); };
  }
  for (const k of ['elementFromPoint', 'elementsFromPoint', 'caretRangeFromPoint', 'caretPositionFromPoint']){
    const f = Document.prototype[k];
    if (f) Document.prototype[k] = function(x, y, ...rest){ return f.call(this, x * z, y * z, ...rest); };
  }

  // ---- vh, vw and @media widths in the style sheets and style attributes
  const VU = new RegExp(`(^|[^\\w.-])(-?\\d*\\.?\\d+)(${UNITS.join('|')})\\b`, 'g');
  const conv = v => v.replace(VU, (m, pre, n, u) => `${pre}calc(var(--uz-${u}) * ${n})`);
  const fixStyle = s => {
    for (let i = s.length - 1; i >= 0; i--){
      const p = s[i]; if (p.startsWith('--uz-')) continue;         // (the page-sized units themselves)
      const v = s.getPropertyValue(p);
      VU.lastIndex = 0;
      if (VU.test(v)){ VU.lastIndex = 0; s.setProperty(p, conv(v), s.getPropertyPriority(p)); }
    }
  };
  const fixMedia = m => {
    const t = m.mediaText, n = t.replace(/(\d*\.?\d+)px/g, (x, v) => Math.round(v * z) + 'px');
    if (n !== t) m.mediaText = n;
  };
  const DONE = new WeakSet();
  const fixSheet = sheet => {
    if (DONE.has(sheet)) return;
    let rules; try { rules = sheet.cssRules; } catch (e){ return; }
    DONE.add(sheet);
    const walk = list => { for (const r of list){
      if (r.media && r.type === 4) fixMedia(r.media);
      if (r.style) fixStyle(r.style);
      if (r.cssRules) walk(r.cssRules);
    } };
    walk(rules);
  };
  const fixAll = () => { for (const s of document.styleSheets) fixSheet(s); };
  const fixEl = el => { if (el.nodeType === 1 && el.getAttribute('style') && /v[hw]|vm/.test(el.getAttribute('style'))) fixStyle(el.style); };
  new MutationObserver(recs => {
    let sheets = false;
    for (const r of recs){
      if (r.type === 'attributes'){ fixEl(r.target); continue; }
      for (const n of r.addedNodes){
        if (n.nodeType !== 1) continue;
        if (n.tagName === 'STYLE' || n.tagName === 'LINK') sheets = true;
        fixEl(n);
        if (n.firstElementChild) for (const c of n.querySelectorAll('[style]')) fixEl(c);
      }
      if (r.target && r.target.tagName === 'STYLE') sheets = true;
    }
    if (sheets) fixAll();
  }).observe(root, {subtree: true, childList: true, attributes: true, attributeFilter: ['style']});
  addEventListener('load', fixAll);          // (linked style sheets, once they have arrived)
})(UIZ);
