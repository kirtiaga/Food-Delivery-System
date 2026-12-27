import { useCallback, useEffect, useRef } from 'react';

// Manual and post-action reloads start immediately and supersede older requests.
// Automatic polls skip a cycle while the current view is still loading.
export function usePolling(load, delay, onInitialLoad) {
  const pending = useRef(new Map());
  const initialCallback = useRef(onInitialLoad);

  useEffect(() => {
    initialCallback.current = onInitialLoad;
  }, [onInitialLoad]);

  const trackedLoad = useCallback(async () => {
    const counts = pending.current;
    counts.set(load, (counts.get(load) || 0) + 1);
    try {
      return await load();
    } finally {
      const remaining = counts.get(load) - 1;
      if (remaining > 0) counts.set(load, remaining);
      else counts.delete(load);
    }
  }, [load]);

  useEffect(() => {
    const initialLoad = window.setTimeout(() => {
      initialCallback.current?.();
      trackedLoad();
    }, 0);
    const interval = window.setInterval(() => {
      if (!pending.current.has(load)) trackedLoad();
    }, delay);
    return () => {
      window.clearTimeout(initialLoad);
      window.clearInterval(interval);
    };
  }, [load, trackedLoad, delay]);

  return trackedLoad;
}
