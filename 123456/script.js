/* Rubén Palacio — Portfolio v2 */
(function () {
  'use strict';

  const $ = (sel, ctx = document) => ctx.querySelector(sel);
  const $$ = (sel, ctx = document) => Array.from(ctx.querySelectorAll(sel));

  /* ---------- Tema claro / oscuro ---------- */
  function initTheme() {
    const root = document.documentElement;
    const btn = $('#theme-toggle');
    const icon = btn && btn.querySelector('i');
    const meta = $('meta[name="theme-color"]');

    const apply = (theme) => {
      if (theme === 'dark') root.setAttribute('data-theme', 'dark');
      else root.removeAttribute('data-theme');
      if (icon) icon.className = theme === 'dark' ? 'fas fa-sun' : 'fas fa-moon';
      if (meta) meta.setAttribute('content', theme === 'dark' ? '#0b1020' : '#f6f7fb');
    };

    let saved = null;
    try { saved = localStorage.getItem('rp-theme'); } catch (e) { /* storage no disponible */ }
    const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    apply(saved || (prefersDark ? 'dark' : 'light'));

    if (btn) {
      btn.addEventListener('click', () => {
        const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
        apply(next);
        try { localStorage.setItem('rp-theme', next); } catch (e) { /* ignorar */ }
      });
    }
  }

  /* ---------- Navbar: sombra al hacer scroll + enlace activo ---------- */
  function initNav() {
    const nav = $('#nav');
    const links = $$('.nav-links a[href^="#"]');
    const sections = links
      .map((a) => $(a.getAttribute('href')))
      .filter(Boolean);

    const onScroll = () => {
      if (nav) nav.classList.toggle('scrolled', window.scrollY > 8);
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });

    if ('IntersectionObserver' in window && sections.length) {
      const io = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const id = '#' + entry.target.id;
          links.forEach((a) => a.classList.toggle('active', a.getAttribute('href') === id));
        });
      }, { rootMargin: '-45% 0px -50% 0px', threshold: 0 });
      sections.forEach((s) => io.observe(s));
    }
  }

  /* ---------- Menú móvil ---------- */
  function initMobileMenu() {
    const btn = $('#menu-btn');
    const links = $('#nav-links');
    if (!btn || !links) return;
    const icon = btn.querySelector('i');

    const close = () => {
      links.classList.remove('open');
      btn.setAttribute('aria-expanded', 'false');
      btn.setAttribute('aria-label', 'Abrir menú');
      if (icon) icon.className = 'fas fa-bars';
    };

    btn.addEventListener('click', () => {
      const open = links.classList.toggle('open');
      btn.setAttribute('aria-expanded', String(open));
      btn.setAttribute('aria-label', open ? 'Cerrar menú' : 'Abrir menú');
      if (icon) icon.className = open ? 'fas fa-xmark' : 'fas fa-bars';
    });

    $$('a', links).forEach((a) => a.addEventListener('click', close));
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
    window.addEventListener('resize', () => { if (window.innerWidth > 768) close(); });
  }

  /* ---------- Animaciones de aparición ---------- */
  function initReveal() {
    const items = $$('.reveal');
    if (!items.length) return;
    if (!('IntersectionObserver' in window)) {
      items.forEach((el) => el.classList.add('in'));
      return;
    }
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('in');
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
    items.forEach((el) => io.observe(el));
  }

  /* ---------- Contadores del hero ---------- */
  function initCounters() {
    const counters = $$('[data-counter]');
    if (!counters.length) return;
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const run = (el) => {
      const target = parseInt(el.getAttribute('data-counter'), 10) || 0;
      if (reduce) { el.textContent = String(target); return; }
      const duration = 900;
      const start = performance.now();
      const tick = (now) => {
        const p = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - p, 3);
        el.textContent = String(Math.round(target * eased));
        if (p < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    };

    if (!('IntersectionObserver' in window)) { counters.forEach(run); return; }
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) { run(entry.target); io.unobserve(entry.target); }
      });
    }, { threshold: 0.5 });
    counters.forEach((el) => io.observe(el));
  }

  /* ---------- Filtros de proyectos ---------- */
  function initFilters() {
    const buttons = $$('.filter');
    const projects = $$('.project');
    if (!buttons.length || !projects.length) return;

    buttons.forEach((btn) => {
      btn.addEventListener('click', () => {
        const filter = btn.getAttribute('data-filter');
        buttons.forEach((b) => {
          const active = b === btn;
          b.classList.toggle('active', active);
          b.setAttribute('aria-selected', String(active));
        });
        projects.forEach((p) => {
          const show = filter === 'all' || p.getAttribute('data-type') === filter;
          p.classList.toggle('hidden', !show);
          if (show) p.classList.add('in');
        });
      });
    });
  }

  /* ---------- Lightbox ---------- */
  function initLightbox() {
    const box = $('#lightbox');
    const img = $('#lightbox-img');
    const counter = $('#lightbox-counter');
    const closeBtn = $('.lightbox-close', box || document);
    const prevBtn = $('.lightbox-prev', box || document);
    const nextBtn = $('.lightbox-next', box || document);
    const triggers = $$('.lightbox-img');
    if (!box || !img || !triggers.length) return;

    let gallery = [];
    let index = 0;
    let lastFocus = null;

    const render = () => {
      const src = gallery[index];
      img.src = src.src;
      img.alt = src.alt || '';
      if (counter) counter.textContent = gallery.length > 1 ? `${index + 1} / ${gallery.length}` : '';
      const single = gallery.length <= 1;
      if (prevBtn) prevBtn.hidden = single;
      if (nextBtn) nextBtn.hidden = single;
    };

    const open = (trigger) => {
      const scope = trigger.closest('.project') || document;
      gallery = $$('.lightbox-img', scope);
      index = Math.max(0, gallery.indexOf(trigger));
      lastFocus = document.activeElement;
      render();
      box.hidden = false;
      document.body.style.overflow = 'hidden';
      if (closeBtn) closeBtn.focus();
    };

    const close = () => {
      box.hidden = true;
      document.body.style.overflow = '';
      img.src = '';
      if (lastFocus && lastFocus.focus) lastFocus.focus();
    };

    const step = (dir) => {
      if (gallery.length < 2) return;
      index = (index + dir + gallery.length) % gallery.length;
      render();
    };

    triggers.forEach((t) => {
      t.setAttribute('tabindex', '0');
      t.setAttribute('role', 'button');
      t.addEventListener('click', () => open(t));
      t.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(t); }
      });
    });

    if (closeBtn) closeBtn.addEventListener('click', close);
    if (prevBtn) prevBtn.addEventListener('click', (e) => { e.stopPropagation(); step(-1); });
    if (nextBtn) nextBtn.addEventListener('click', (e) => { e.stopPropagation(); step(1); });
    box.addEventListener('click', (e) => { if (e.target === box) close(); });

    document.addEventListener('keydown', (e) => {
      if (box.hidden) return;
      if (e.key === 'Escape') close();
      else if (e.key === 'ArrowLeft') step(-1);
      else if (e.key === 'ArrowRight') step(1);
    });

    // Swipe en móvil
    let startX = 0;
    box.addEventListener('touchstart', (e) => { startX = e.changedTouches[0].screenX; }, { passive: true });
    box.addEventListener('touchend', (e) => {
      const dx = e.changedTouches[0].screenX - startX;
      if (Math.abs(dx) > 50) step(dx < 0 ? 1 : -1);
    }, { passive: true });
  }

  /* ---------- Año del footer + PDFs en pestaña nueva ---------- */
  function initMisc() {
    const year = $('#year');
    if (year) year.textContent = String(new Date().getFullYear());

    $$('a[href$=".pdf"]').forEach((a) => {
      if (a.hasAttribute('download')) return;
      if (!a.getAttribute('target')) {
        a.setAttribute('target', '_blank');
        a.setAttribute('rel', 'noopener noreferrer');
      }
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    initTheme();
    initNav();
    initMobileMenu();
    initReveal();
    initCounters();
    initFilters();
    initLightbox();
    initMisc();
  });
})();
