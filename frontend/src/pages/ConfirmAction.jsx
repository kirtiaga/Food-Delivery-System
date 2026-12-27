import { useCallback, useEffect, useRef, useState } from 'react';

function isAvailable(element) {
  return Boolean(element?.isConnected && !element.disabled);
}

export function ConfirmAction({
  children,
  message,
  confirmLabel,
  onConfirm,
  disabled = false,
  className = 'secondary-button',
  ariaLabel,
}) {
  const [confirming, setConfirming] = useState(false);
  const confirmRef = useRef(null);
  const triggerRef = useRef(null);
  const restoreFocus = useRef(false);
  const stopTracking = useRef(null);

  const trackConfirmationFocus = useCallback(() => {
    stopTracking.current?.();
    const containers = [];
    let node = confirmRef.current?.parentElement;
    while (node && node !== document.body) {
      if (node.matches('article, section, main')) containers.push(node);
      node = node.parentElement;
    }

    let focused = null;
    let active = true;

    function moveToFallback() {
      for (const container of containers) {
        if (!container.isConnected) continue;
        const target =
          container.querySelector('[role="alert"]') ||
          container.querySelector('h1, h2, h3') ||
          container.querySelector('[role="status"]');
        if (target) {
          if (!target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1');
          focused = target;
          target.focus();
          return;
        }
      }
    }

    function checkFocus() {
      if (!active || restoreFocus.current) return;
      const current = document.activeElement;
      const lost =
        !current || current === document.body || !current.isConnected || current.disabled;
      if (lost) moveToFallback();
    }

    function handleFocusIn(event) {
      if (event.target !== focused && event.target !== confirmRef.current) stop();
    }

    function handlePointerDown(event) {
      if (!confirmRef.current?.contains(event.target)) stop();
    }

    function handleKeyDown(event) {
      if (event.key === 'Tab') stop();
    }

    const observer = new MutationObserver(checkFocus);

    function stop() {
      if (!active) return;
      active = false;
      observer.disconnect();
      document.removeEventListener('focusin', handleFocusIn);
      document.removeEventListener('pointerdown', handlePointerDown, true);
      document.removeEventListener('keydown', handleKeyDown, true);
      if (stopTracking.current === stop) stopTracking.current = null;
    }

    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ['disabled'],
    });
    document.addEventListener('focusin', handleFocusIn);
    document.addEventListener('pointerdown', handlePointerDown, true);
    document.addEventListener('keydown', handleKeyDown, true);
    stopTracking.current = stop;

    return {
      restore() {
        if (!active) return;
        if (isAvailable(triggerRef.current)) {
          focused = triggerRef.current;
          triggerRef.current.focus();
        } else {
          moveToFallback();
        }
      },
      finish() {
        window.setTimeout(() => {
          checkFocus();
          stop();
        }, 0);
      },
      stop,
    };
  }, []);

  const confirmationFocus = useRef(null);

  useEffect(() => {
    if (confirming) {
      confirmRef.current?.focus();
    } else if (restoreFocus.current) {
      restoreFocus.current = false;
      if (confirmationFocus.current) {
        confirmationFocus.current.restore();
      } else {
        triggerRef.current?.focus();
      }
    }
  }, [confirming]);

  useEffect(() => {
    return () => {
      // The action can remove this component before its closing render.
      const tracking = confirmationFocus.current;
      if (tracking) {
        restoreFocus.current = false;
        tracking.finish();
      }
    };
  }, []);

  function handleConfirm() {
    restoreFocus.current = true;
    const tracking = trackConfirmationFocus();
    confirmationFocus.current = tracking;
    setConfirming(false);
    const result = onConfirm();
    Promise.resolve(result).then(
      () => tracking.finish(),
      () => tracking.finish(),
    );
  }

  function cancelConfirmation() {
    restoreFocus.current = true;
    confirmationFocus.current = null;
    setConfirming(false);
  }

  if (confirming) {
    return (
      <div
        className="confirm-action"
        role="group"
        aria-label={message}
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            cancelConfirmation();
          }
        }}
      >
        <p>{message}</p>
        <div className="inline-actions">
          <button
            className={className}
            disabled={disabled}
            onClick={handleConfirm}
            ref={confirmRef}
            type="button"
          >
            {confirmLabel}
          </button>
          <button
            className="secondary-button"
            disabled={disabled}
            onClick={cancelConfirmation}
            type="button"
          >
            Go back
          </button>
        </div>
      </div>
    );
  }

  return (
    <button
      aria-label={ariaLabel}
      className={className}
      disabled={disabled}
      onClick={() => {
        stopTracking.current?.();
        confirmationFocus.current = null;
        setConfirming(true);
      }}
      ref={triggerRef}
      type="button"
    >
      {children}
    </button>
  );
}
