import { useEffect, useRef, useState } from 'react';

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

  useEffect(() => {
    if (confirming) {
      confirmRef.current?.focus();
    } else if (restoreFocus.current) {
      restoreFocus.current = false;
      triggerRef.current?.focus();
    }
  }, [confirming]);

  if (confirming) {
    return (
      <div
        className="confirm-action"
        role="group"
        aria-label={message}
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            restoreFocus.current = true;
            setConfirming(false);
          }
        }}
      >
        <p>{message}</p>
        <div className="inline-actions">
          <button
            className={className}
            disabled={disabled}
            onClick={() => {
              setConfirming(false);
              onConfirm();
            }}
            ref={confirmRef}
            type="button"
          >
            {confirmLabel}
          </button>
          <button
            className="secondary-button"
            disabled={disabled}
            onClick={() => {
              restoreFocus.current = true;
              setConfirming(false);
            }}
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
      onClick={() => setConfirming(true)}
      ref={triggerRef}
      type="button"
    >
      {children}
    </button>
  );
}
