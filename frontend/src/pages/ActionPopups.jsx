import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import {
  FEEDBACK_EVENT,
  clearInteraction,
  currentInteraction,
  recordInteraction,
  showFeedback,
} from '../feedback.js';
import './action-popups.css';

function Popup({ popup, onClose }) {
  useEffect(() => {
    const timer = window.setTimeout(() => onClose(popup.id), 10000);
    return () => window.clearTimeout(timer);
  }, [popup, onClose]);

  return (
    <div className={`action-popup action-popup-${popup.type}`}>
      <span className="action-popup-icon" aria-hidden="true">
        {popup.type === 'error' ? '!' : '✓'}
      </span>
      <div className="action-popup-content">
        <strong>{popup.title}</strong>
        <p>{popup.message}</p>
      </div>
      <button
        type="button"
        className="action-popup-close"
        aria-label={`Dismiss ${popup.title.toLowerCase()} message`}
        onClick={() => onClose(popup.id)}
      >
        ×
      </button>
    </div>
  );
}

let nextId = 0;

export function ActionPopups() {
  const [popups, setPopups] = useState([]);
  const containerRef = useRef(null);

  useLayoutEffect(() => {
    const container = containerRef.current;
    const root = container?.parentElement;
    if (!container || !root) return undefined;
    const previousPadding = root.style.paddingTop;
    const previousAnchor = root.style.overflowAnchor;

    function updateSpace() {
      const height = container.childElementCount
        ? Math.ceil(container.getBoundingClientRect().height)
        : 0;
      root.style.paddingTop = height ? `${height}px` : previousPadding;
    }

    root.style.overflowAnchor = 'none';
    updateSpace();
    const observer = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(updateSpace) : null;
    observer?.observe(container);
    window.addEventListener('resize', updateSpace);

    return () => {
      observer?.disconnect();
      window.removeEventListener('resize', updateSpace);
      root.style.paddingTop = previousPadding;
      root.style.overflowAnchor = previousAnchor;
    };
  }, [popups]);

  useEffect(() => {
    const recent = [];

    function add(event) {
      const { type, title, message } = event.detail;
      const now = Date.now();
      const duplicate =
        type === 'error' &&
        recent.some(
          (item) => item.message === message && item.type === type && now - item.time < 1500,
        );
      if (duplicate) return;
      recent.push({ type, message, time: now });
      while (recent.length > 10) recent.shift();
      setPopups((current) => {
        const remaining =
          type === 'success' ? current.filter((popup) => popup.type !== 'error') : current;
        return [...remaining, { id: ++nextId, type, title, message }].slice(-3);
      });
    }

    function onClick(event) {
      const target = event.target instanceof Element ? event.target : null;
      if (!target || target.closest('.action-popups')) return;
      const button = target.closest('button, a, summary');
      if (!button || button.disabled) return;
      const label = `${button.getAttribute('aria-label') || ''} ${button.textContent || ''}`
        .trim()
        .toLowerCase();
      const read = button.tagName === 'BUTTON' && /refresh|try again|retry|load more/.test(label);
      recordInteraction(read ? 'read' : 'action');
    }

    function onSubmit() {
      const current = currentInteraction();
      if (!current || Date.now() - current.time > 100) recordInteraction('action');
    }

    function onChange(event) {
      if (event.target instanceof HTMLInputElement && event.target.type === 'file') {
        recordInteraction('action');
      }
    }

    function onInvalid(event) {
      const current = currentInteraction();
      if (current?.invalid) return;
      if (current) current.invalid = true;
      else recordInteraction('action').invalid = true;
      showFeedback(
        'error',
        'Check your details',
        event.target.validationMessage || 'Please complete the required fields.',
      );
    }

    const selector = '.form-error, .catalog-error, .rider-feedback';

    function collectErrors(node, found) {
      if (node.nodeType === Node.TEXT_NODE) {
        const parent = node.parentElement?.closest(selector);
        if (parent) found.add(parent);
        return;
      }
      if (node.nodeType !== Node.ELEMENT_NODE) return;
      if (node.closest('.action-popups')) return;
      const parent = node.closest(selector);
      if (parent) found.add(parent);
      node.querySelectorAll(selector).forEach((element) => found.add(element));
    }

    const observer = new MutationObserver((mutations) => {
      const current = currentInteraction();
      if (!current || current.failed) return;
      if (Date.now() - current.time > 20000) return;
      const found = new Set();
      for (const mutation of mutations) {
        if (mutation.type === 'characterData') collectErrors(mutation.target, found);
        mutation.addedNodes?.forEach((node) => collectErrors(node, found));
      }
      for (const element of found) {
        const copy = element.cloneNode(true);
        copy.querySelectorAll('button').forEach((button) => button.remove());
        const message = copy.textContent.trim();
        if (!message) continue;
        // Background polling can display errors long after the last action.
        if (Date.now() - current.time > 3000 && !/location/i.test(message)) continue;
        showFeedback('error', 'Request failed', message);
        break;
      }
    });

    window.addEventListener(FEEDBACK_EVENT, add);
    document.addEventListener('click', onClick, true);
    document.addEventListener('submit', onSubmit, true);
    document.addEventListener('change', onChange, true);
    document.addEventListener('invalid', onInvalid, true);
    observer.observe(document.body, { childList: true, subtree: true, characterData: true });

    return () => {
      window.removeEventListener(FEEDBACK_EVENT, add);
      document.removeEventListener('click', onClick, true);
      document.removeEventListener('submit', onSubmit, true);
      document.removeEventListener('change', onChange, true);
      document.removeEventListener('invalid', onInvalid, true);
      observer.disconnect();
      clearInteraction();
    };
  }, []);

  const [close] = useState(() => (id) => {
    setPopups((current) => current.filter((popup) => popup.id !== id));
  });

  return (
    <section
      ref={containerRef}
      className={`action-popups${popups.length ? ' action-popups-visible' : ''}`}
      aria-label="Action messages"
      aria-live="polite"
    >
      {popups.map((popup) => (
        <Popup key={popup.id} popup={popup} onClose={close} />
      ))}
    </section>
  );
}
