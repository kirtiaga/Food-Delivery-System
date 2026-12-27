const TAB_KEY = 'food-delivery-auth-tab';
const MIGRATION_KEY = 'food-delivery-auth-tab-migration';
const VALID_ID = /^[a-f0-9]{32}$/;

let activeTabId = null;
let releaseTabLock = null;

function readStorage(key) {
  try {
    return sessionStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeStorage(key, value) {
  try {
    if (value === null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, value);
  } catch {
    // The in-memory identifier still isolates this tab until it is reloaded.
  }
}

function createId() {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
}

function tryAcquire(id) {
  return new Promise((resolve) => {
    navigator.locks
      .request(`food-delivery-auth-tab-${id}`, { ifAvailable: true }, (lock) => {
        if (!lock) {
          resolve(false);
          return undefined;
        }
        resolve(true);
        return new Promise((release) => {
          releaseTabLock = release;
        });
      })
      .catch(() => resolve(false));
  });
}

async function acquire(id, attempts) {
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    if (await tryAcquire(id)) return true;
    if (attempt < attempts - 1) {
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
  }
  return false;
}

function hasLegacySession() {
  return document.cookie
    .split('; ')
    .some(
      (part) => part.startsWith('csrf_access_token=') || part.startsWith('csrf_refresh_token='),
    );
}

export function getAuthTabId() {
  return activeTabId;
}

export function hasPendingSessionMigration() {
  return Boolean(activeTabId && readStorage(MIGRATION_KEY) === '1');
}

export function finishSessionMigration() {
  writeStorage(MIGRATION_KEY, null);
}

export async function initializeTabSession() {
  const url = new URL(window.location.href);
  const forceNew = url.searchParams.get('new-session') === '1';
  const stored = readStorage(TAB_KEY);
  const navigation = performance.getEntriesByType?.('navigation')?.[0];
  const restoring = navigation?.type === 'reload' || navigation?.type === 'back_forward';
  let id = !forceNew && stored && VALID_ID.test(stored) ? stored : null;
  const isNew = !id;

  if (navigator.locks?.request) {
    if (id) {
      const acquired = await acquire(id, restoring ? 10 : 3);
      if (!acquired) {
        // Duplicating a tab copies sessionStorage; give the duplicate its own session.
        id = null;
      }
    }
    if (!id) {
      do {
        id = createId();
      } while (!(await tryAcquire(id)));
    }
  } else if (!id) {
    id = createId();
  }

  activeTabId = id;
  writeStorage(TAB_KEY, id);

  if (isNew || id !== stored) {
    writeStorage(MIGRATION_KEY, null);
    if (!isNew || forceNew || (stored && id !== stored)) {
      writeStorage('customer-city', null);
    }
    if (!forceNew && !stored && restoring && hasLegacySession()) {
      writeStorage(MIGRATION_KEY, '1');
    }
  }

  if (forceNew) {
    url.searchParams.delete('new-session');
    window.history.replaceState(
      window.history.state,
      '',
      `${url.pathname}${url.search}${url.hash}`,
    );
  }

  window.addEventListener('pagehide', () => {
    releaseTabLock?.();
    releaseTabLock = null;
  });
  window.addEventListener('pageshow', (event) => {
    if (event.persisted && navigator.locks?.request && activeTabId) {
      void acquire(activeTabId, 3).then((acquired) => {
        if (!acquired) {
          writeStorage(TAB_KEY, null);
          window.location.reload();
        }
      });
    }
  });
}
