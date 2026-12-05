(() => {
  const root = document.querySelector('[data-price-install]');
  if (!root) return;
  const install = root.querySelector('[data-price-install-prompt]');
  const status = root.querySelector('[data-price-install-status]');
  let prompt;
  window.addEventListener('beforeinstallprompt', event => {
    event.preventDefault(); prompt = event; install.hidden = false;
  });
  install.addEventListener('click', async () => {
    const current = prompt;
    if (!current) return;
    prompt = null; install.hidden = true;
    try {
      await current.prompt();
      const choice = await current.userChoice;
      status.textContent = choice.outcome === 'accepted' ? 'Installazione richiesta.' : 'Puoi aggiungere il collegamento anche dal menu del browser.';
    } catch (_) { status.textContent = 'Usa il menu del browser per aggiungere il collegamento.'; }
  });
  window.addEventListener('appinstalled', () => {
    prompt = null; install.hidden = true; status.textContent = 'Prezzi LD installata.';
  });
  root.querySelector('[data-price-copy-link]').addEventListener('click', async () => {
    const link = new URL('/search/prezzi-rapidi', window.location.origin).href;
    try {
      await navigator.clipboard.writeText(link);
      status.textContent = 'Link copiato. Aprilo nel browser per aggiungere il collegamento.';
    } catch (_) { status.textContent = `Link diretto: ${link}`; }
  });
})();
