'use strict';

function initNavigation() {
  const button = document.querySelector('.mobile-menu-btn');
  if (!button) return;
  const nav = document.getElementById(button.getAttribute('aria-controls'));
  if (!nav) return;

  const mobile = window.matchMedia('(max-width: 65rem)');
  function setExpanded(expanded, restoreFocus = false) {
    button.setAttribute('aria-expanded', String(expanded));
    if (restoreFocus) button.focus();
    nav.hidden = !expanded;
  }

  function adjustToViewport() {
    button.hidden = !mobile.matches;
    setExpanded(!mobile.matches, mobile.matches && nav.contains(document.activeElement));
  }

  button.addEventListener('click', () => setExpanded(nav.hidden));
  window.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && mobile.matches && !nav.hidden) {
      setExpanded(false, button === document.activeElement || nav.contains(document.activeElement));
    }
  });
  document.addEventListener('click', (event) => {
    if (mobile.matches && !nav.hidden && !button.contains(event.target) && !nav.contains(event.target)) {
      setExpanded(false, nav.contains(document.activeElement));
    }
  });
  nav.addEventListener('click', (event) => {
    const link = event.target.closest('a[href^="#"]');
    if (!link || !mobile.matches) return;
    const target = document.getElementById(link.hash.slice(1));
    if (target) {
      target.tabIndex = -1;
      target.focus({preventScroll: true});
    }
    setExpanded(false, !target);
  });
  mobile.addEventListener('change', adjustToViewport);
  adjustToViewport();
}

function initTheme() {
  const onSystem = window.matchMedia('(prefers-color-scheme: dark)').matches;
  let remembered = null;
  try { remembered = localStorage.getItem('theme'); } catch { /* Storage is optional. */ }
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'theme-toggle';
  function setTheme(dark) {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    button.setAttribute('aria-label', dark ? 'Activar tema claro' : 'Activar tema oscuro');
    button.textContent = dark ? '☀' : '◐';
  }
  setTheme(remembered ? remembered === 'dark' : onSystem);
  button.addEventListener('click', () => {
    const dark = document.documentElement.dataset.theme !== 'dark';
    setTheme(dark);
    try { localStorage.setItem('theme', dark ? 'dark' : 'light'); } catch { /* Keep current theme for this page. */ }
  });
  document.body.append(button);
}

function initGallery() {
  const dialog = document.getElementById('galeria');
  if (typeof dialog?.showModal !== 'function') return;
  const picture = dialog.querySelector('img');
  const caption = dialog.querySelector('figcaption');
  const actions = dialog.querySelector('.lightbox-actions');
  const close = dialog.querySelector('.lightbox-close');
  let active = [];
  let index = 0;
  let opener = null;

  function show(indexToShow) {
    index = (indexToShow + active.length) % active.length;
    const link = active[index];
    const label = link.querySelector('img').alt;
    picture.src = link.href;
    picture.alt = label;
    caption.textContent = active.length > 1 ? `${label} · ${index + 1} de ${active.length}` : label;
    actions.hidden = active.length < 2;
  }

  document.querySelectorAll('.asset-link').forEach((link) => {
    link.addEventListener('click', (event) => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      active = Array.from(link.closest('.asset-group').querySelectorAll('.asset-link'));
      opener = link;
      show(active.indexOf(link));
      dialog.showModal();
      close.focus();
    });
  });
  close.addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => opener?.focus());
  dialog.addEventListener('click', (event) => {
    if (event.target === dialog) {
      const area = dialog.getBoundingClientRect();
      if (event.clientX < area.left || event.clientX > area.right ||
          event.clientY < area.top || event.clientY > area.bottom) dialog.close();
    }
  });
  dialog.addEventListener('keydown', (event) => {
    if (active.length > 1 && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
      event.preventDefault();
      show(index + (event.key === 'ArrowLeft' ? -1 : 1));
    }
  });
  actions.querySelectorAll('[data-direction]').forEach((button) => {
    button.addEventListener('click', () => show(index + Number(button.dataset.direction)));
  });
}

function initCarousel(track) {
  const controls = track.previousElementSibling;
  const cards = Array.from(track.children);
  const previous = controls.querySelector('[data-step="-1"]');
  const next = controls.querySelector('[data-step="1"]');
  const count = controls.querySelector('.carousel-count');
  track.classList.add('carousel-track');
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');

  function position() {
    const css = getComputedStyle(track);
    const rows = Number(css.getPropertyValue('--carousel-rows')) || 1;
    const columns = Number(css.getPropertyValue('--carousel-columns')) || 1;
    const leading = cards[0].getBoundingClientRect().left;
    const stops = cards.filter((_, i) => i % rows === 0)
      .map((card) => card.getBoundingClientRect().left - leading);
    const last = Math.max(0, stops.length - columns);
    const active = stops.slice(0, last + 1).reduce((closest, offset, i) =>
      Math.abs(offset - track.scrollLeft) < Math.abs(stops[closest] - track.scrollLeft) ? i : closest, 0);
    return {rows, columns, stops, last, active};
  }

  function refresh() {
    const {rows, columns, last, active} = position();
    previous.setAttribute('aria-disabled', String(active === 0));
    next.setAttribute('aria-disabled', String(active === last));
    const firstItem = active * rows + 1;
    const lastItem = Math.min(cards.length, (active + columns) * rows);
    const range = firstItem === lastItem ? firstItem : `${firstItem}–${lastItem}`;
    const label = `${range} / ${cards.length}`;
    if (count.textContent !== label) count.textContent = label;
  }

  function move(delta) {
    const {active, last, stops} = position();
    const target = delta === 'start' ? 0 : delta === 'end' ? last : active + delta;
    if (target < 0 || target > last) return;
    track.scrollTo({left: stops[target], behavior: reduced.matches ? 'instant' : 'smooth'});
  }

  previous.addEventListener('click', () => move(-1));
  next.addEventListener('click', () => move(1));
  track.addEventListener('scroll', refresh, {passive: true});
  track.addEventListener('keydown', (event) => {
    if (event.target !== track || !['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    switch (event.key) {
      case 'ArrowLeft': move(-1); break;
      case 'ArrowRight': move(1); break;
      case 'Home': move('start'); break;
      case 'End': move('end'); break;
    }
  });
  if ('ResizeObserver' in window) new ResizeObserver(refresh).observe(track);
  else window.addEventListener('resize', refresh);
  refresh();
  controls.hidden = false;
}

initNavigation();
initTheme();
initGallery();
document.querySelectorAll('[data-carousel-track]').forEach(initCarousel);

function initExperienceSummary() {
  const panel = document.querySelector('#experiencia-acumulada');
  if (!panel) return;
  const sectors = [...panel.querySelectorAll('[data-periods]')];
  const calendar = new Intl.DateTimeFormat('es', {
    year: 'numeric', month: 'numeric', timeZone: 'Europe/Madrid',
  });

  function ordinal(value) {
    const [year, month] = value.split('-').map(Number);
    return year * 12 + month - 1;
  }

  function totalMonths(ranges, now) {
    // Intervals are exclusive at the end. Completed jobs include their last
    // stated month; ongoing jobs accrue the current month only once it ends.
    const intervals = ranges.split(' ').map((range) => {
      const [from, to] = range.split(':');
      return [ordinal(from), Math.min(now, to ? ordinal(to) + 1 : now)];
    }).filter(([start, end]) => end > start).sort((a, b) => a[0] - b[0]);
    let total = 0;
    let coveredUntil = -Infinity;
    for (const [start, end] of intervals) {
      total += Math.max(0, end - Math.max(start, coveredUntil));
      coveredUntil = Math.max(end, coveredUntil);
    }
    return total;
  }

  function label(months) {
    const years = Math.floor(months / 12);
    const rest = months % 12;
    const parts = [];
    if (years) parts.push(`${years} ${years === 1 ? 'año' : 'años'}`);
    if (rest || !years) parts.push(`${rest} ${rest === 1 ? 'mes' : 'meses'}`);
    return parts.join(' y ');
  }

  function refresh() {
    const fields = Object.fromEntries(calendar.formatToParts(new Date()).map(({type, value}) => [type, value]));
    const now = Number(fields.year) * 12 + Number(fields.month) - 1;
    const totals = sectors.map((sector) => totalMonths(sector.dataset.periods, now));
    const max = Math.max(60, Math.ceil(Math.max(...totals) / 60) * 60);
    sectors.forEach((sector, i) => {
      const meter = sector.querySelector('meter');
      const duration = label(totals[i]);
      meter.max = max;
      meter.value = totals[i];
      meter.setAttribute('aria-valuetext', duration);
      sector.querySelector('.experience-total').textContent = duration;
    });
    panel.querySelector('.experience-scale').textContent = `Escala común: ${label(max)}.`;
    panel.hidden = false;
  }

  refresh();
  window.addEventListener('pageshow', refresh);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
  window.setInterval(() => { if (!document.hidden) refresh(); }, 60000);
}

initExperienceSummary();
