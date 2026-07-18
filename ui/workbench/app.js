(() => {
  'use strict';

  const state = document.querySelector('#interface-state');
  const label = document.querySelector('#interface-state-label');
  if (!state || !label) return;

  const setState = (value, message) => {
    state.dataset.state = value;
    label.textContent = message;
  };

  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 3500);

  fetch('/health', {
    cache: 'no-store',
    credentials: 'same-origin',
    redirect: 'error',
    signal: controller.signal,
  })
    .then((response) => {
      setState(
        response.ok ? 'available' : 'unavailable',
        response.ok ? 'Interface available' : 'Interface unavailable',
      );
    })
    .catch(() => setState('unavailable', 'Interface unavailable'))
    .finally(() => window.clearTimeout(timeout));

  const infoButtons = Array.from(document.querySelectorAll('.info-button'));

  const closeInfo = (except = null) => {
    infoButtons.forEach((button) => {
      if (button === except) return;
      button.setAttribute('aria-expanded', 'false');
      button.closest('.info')?.removeAttribute('data-open');
    });
  };

  infoButtons.forEach((button) => {
    button.addEventListener('click', (event) => {
      event.stopPropagation();
      const container = button.closest('.info');
      container?.removeAttribute('data-dismissed');
      const willOpen = container?.dataset.open !== 'true';
      closeInfo(button);
      button.setAttribute('aria-expanded', String(willOpen));
      if (container) {
        if (willOpen) container.dataset.open = 'true';
        else container.removeAttribute('data-open');
      }
    });
    button.addEventListener('focus', () => {
      button.closest('.info')?.removeAttribute('data-dismissed');
    });
    button.addEventListener('mouseenter', () => {
      button.closest('.info')?.removeAttribute('data-dismissed');
    });
    button.addEventListener('blur', () => {
      button.closest('.info')?.removeAttribute('data-dismissed');
    });
  });

  document.addEventListener('click', () => closeInfo());
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    closeInfo();
    infoButtons.forEach((button) => {
      button.closest('.info')?.setAttribute('data-dismissed', 'true');
    });
  });
})();
