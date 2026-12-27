(function () {
  let preference = 'system';
  try {
    preference = window.localStorage.getItem('food-delivery-theme') || 'system';
  } catch {
    // Use the system theme when browser storage is unavailable.
  }
  const dark =
    preference === 'dark' ||
    (preference !== 'light' &&
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-color-scheme: dark)').matches);
  const theme = dark ? 'dark' : 'light';
  document.documentElement.dataset.theme = theme;
  document.documentElement.style.colorScheme = theme;
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute('content', dark ? '#101815' : '#f5f7fb');
})();
