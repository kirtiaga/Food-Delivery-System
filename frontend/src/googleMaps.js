let loading = null;

export function loadGoogleMaps(key) {
  if (window.google?.maps?.Map && window.google.maps.OverlayView) {
    return Promise.resolve(window.google.maps);
  }
  if (loading) return loading;

  loading = new Promise((resolve, reject) => {
    const script = document.createElement('script');
    const callback = 'foodDeliveryGoogleMapsLoaded';
    let settled = false;

    function finish(error) {
      if (settled) return;
      settled = true;
      window.clearTimeout(timer);
      delete window[callback];
      if (error) {
        script.remove();
        loading = null;
        reject(error);
      } else {
        resolve(window.google.maps);
      }
    }

    const timer = window.setTimeout(() => finish(new Error('Google Maps could not load.')), 15000);
    window[callback] = () => {
      if (window.google?.maps?.Map) finish();
      else finish(new Error('Google Maps could not load.'));
    };
    script.onerror = () => finish(new Error('Google Maps could not load.'));
    const params = new URLSearchParams({
      key,
      v: 'weekly',
      loading: 'async',
      callback,
      language: 'en',
      region: 'IN',
    });
    script.src = `https://maps.googleapis.com/maps/api/js?${params}`;
    script.async = true;
    document.head.appendChild(script);
  });
  return loading;
}

export function createSessionToken() {
  if (window.crypto?.randomUUID) return window.crypto.randomUUID();
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
}
