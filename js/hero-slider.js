// Home hero slider: advances every 6 s; arrows, dots, swipe and a pause button also work.
// With "reduce motion" the photos still change, but without the fade (css/hero-slider.css).
(function () {
  const root = document.getElementById('hero-slider');
  if (!root) return;
  const INTERVAL = 6000;
  const slides = [...root.querySelectorAll('.hs-slide')];
  const dots = [...root.querySelectorAll('.hs-dot')];
  const pauseBtn = root.querySelector('.hs-pause');
  let current = 0;
  let timer = null;
  let request = 0;
  let paused = false;
  let held = false; // mouse over or keyboard focus inside

  function load(i) {
    const img = slides[i].querySelector('img');
    if (img.dataset.src) {
      img.srcset = img.dataset.srcset;
      img.src = img.dataset.src;
      delete img.dataset.src;
      delete img.dataset.srcset;
    }
    return img.decode ? img.decode().catch(() => {}) : Promise.resolve();
  }

  function show(i) {
    const next = (i + slides.length) % slides.length;
    const id = ++request;
    clearTimeout(timer);
    // wait for the photo so a slow connection never shows an empty frame
    load(next).then(() => {
      if (id !== request) return;
      current = next;
      slides.forEach((s, n) => {
        const on = n === next;
        s.classList.toggle('is-active', on);
        if (on) s.removeAttribute('aria-hidden'); else s.setAttribute('aria-hidden', 'true');
        s.querySelector('a').tabIndex = on ? 0 : -1;
        if (on) dots[n].setAttribute('aria-current', 'true'); else dots[n].removeAttribute('aria-current');
      });
      schedule();
    });
  }

  function schedule() {
    clearTimeout(timer);
    if (paused || held || document.hidden) return;
    timer = setTimeout(() => show(current + 1), INTERVAL);
    load((current + 1) % slides.length);
  }

  function renderPause() {
    pauseBtn.setAttribute('aria-label', paused ? 'Play slideshow' : 'Pause slideshow');
    pauseBtn.firstElementChild.className = paused ? 'fas fa-play' : 'fas fa-pause';
  }

  root.querySelector('.hs-prev').addEventListener('click', () => show(current - 1));
  root.querySelector('.hs-next').addEventListener('click', () => show(current + 1));
  dots.forEach((d, n) => d.addEventListener('click', () => show(n)));
  pauseBtn.addEventListener('click', () => { paused = !paused; renderPause(); schedule(); });

  const updateHold = () => {
    held = root.matches(':hover') && window.matchMedia('(hover: hover)').matches || !!root.querySelector(':focus-visible');
    schedule();
  };
  root.addEventListener('mouseenter', updateHold);
  root.addEventListener('mouseleave', updateHold);
  root.addEventListener('focusin', updateHold);
  root.addEventListener('focusout', () => setTimeout(updateHold));
  document.addEventListener('visibilitychange', schedule);

  let startX = null;
  let startY = 0;
  root.addEventListener('touchstart', e => { startX = e.touches[0].clientX; startY = e.touches[0].clientY; }, { passive: true });
  root.addEventListener('touchend', e => {
    if (startX === null) return;
    const dx = e.changedTouches[0].clientX - startX;
    const dy = e.changedTouches[0].clientY - startY;
    startX = null;
    if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy)) show(current + (dx < 0 ? 1 : -1));
  }, { passive: true });

  renderPause();
  schedule();
})();
