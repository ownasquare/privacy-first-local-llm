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
})();
