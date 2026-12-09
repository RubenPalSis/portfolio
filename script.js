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

  const leftOf = (card) => card.getBoundingClientRect().left - cards[0].getBoundingClientRect().left;
  const visibleIndex = () => cards.reduce((best, card, i) =>
    Math.abs(leftOf(card) - track.scrollLeft) < Math.abs(leftOf(cards[best]) - track.scrollLeft) ? i : best, 0);
  function refresh() {
    const active = visibleIndex();
    previous.setAttribute('aria-disabled', String(active === 0));
    next.setAttribute('aria-disabled', String(active === cards.length - 1));
    const label = `${active + 1} / ${cards.length}`;
    if (count.textContent !== label) count.textContent = label;
  }

  function go(index) {
    if (index < 0 || index >= cards.length) return;
    track.scrollTo({left: leftOf(cards[index]), behavior: reduced.matches ? 'instant' : 'smooth'});
  }

  previous.addEventListener('click', () => go(visibleIndex() - 1));
  next.addEventListener('click', () => go(visibleIndex() + 1));
  track.addEventListener('scroll', refresh, {passive: true});
  track.addEventListener('keydown', (event) => {
    if (event.target !== track || !['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    switch (event.key) {
      case 'ArrowLeft': go(visibleIndex() - 1); break;
      case 'ArrowRight': go(visibleIndex() + 1); break;
      case 'Home': go(0); break;
      case 'End': go(cards.length - 1); break;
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
