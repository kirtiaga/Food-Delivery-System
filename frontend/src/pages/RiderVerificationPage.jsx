import { useEffect, useRef, useState } from 'react';
import {
  getRiderVerification,
  reopenRiderVerification,
  submitRiderVerification,
  uploadRiderDocument,
} from '../api.js';
import { VerificationDocument } from './VerificationDocument.jsx';
import { DOCUMENT_LABELS } from './verificationDocuments.js';

const MAX_BYTES = 5 * 1024 * 1024;
const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'application/pdf'];

export function RiderVerificationPage({ user, onApproved }) {
  const [details, setDetails] = useState(null);
  const [name, setName] = useState(user.fullName || '');
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const approvedCallback = useRef(onApproved);
  const operation = useRef(false);
  const version = useRef(0);

  useEffect(() => {
    approvedCallback.current = onApproved;
  }, [onApproved]);

  function applyDetails(next) {
    setDetails(next);
    if (next.status === 'APPROVED') approvedCallback.current?.();
  }

  useEffect(() => {
    let active = true;
    let first = true;
    async function load() {
      if (operation.current) return;
      const current = version.current;
      try {
        const next = await getRiderVerification();
        if (!active || current !== version.current) return;
        setDetails(next);
        if (first) {
          setName(next.aadhaarName || user.fullName || '');
          first = false;
        }
        if (next.status === 'APPROVED') approvedCallback.current?.();
      } catch (failure) {
        if (active && current === version.current && first) setError(failure.message);
      }
    }
    load();
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') load();
    }, 15000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [user.id, user.fullName]);

  async function run(action, task, success) {
    if (operation.current) return;
    operation.current = true;
    version.current += 1;
    setBusy(action);
    setError('');
    setNotice('');
    try {
      const next = await task();
      applyDetails(next);
      setNotice(success);
    } catch (failure) {
      setError(failure.message);
    } finally {
      operation.current = false;
      setBusy('');
    }
  }

  function upload(event, type) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    setError('');
    setNotice('');
    const allowed = type === 'PHOTO' ? ALLOWED_TYPES.slice(0, 2) : ALLOWED_TYPES;
    if (!allowed.includes(file.type)) {
      setError(
        type === 'PHOTO'
          ? 'Choose a JPG or PNG image for your photo.'
          : 'Choose a JPG, PNG, or PDF file.',
      );
      return;
    }
    if (!file.size || file.size > MAX_BYTES) {
      setError('Choose a file that is smaller than 5 MB and is not empty.');
      return;
    }
    run(type, () => uploadRiderDocument(type, file), `${DOCUMENT_LABELS[type]} uploaded.`);
  }

  function submit(event) {
    event.preventDefault();
    run(
      'submit',
      () => submitRiderVerification(name.trim(), consent),
      'Your documents have been sent to the admin for review.',
    );
  }

  async function refresh() {
    await run('refresh', getRiderVerification, '');
  }

  const editable = details?.status === 'PENDING' && !details.submittedAt;
  const uploaded = new Map((details?.documents || []).map((item) => [item.type, item]));
  const allUploaded = details?.requiredDocuments.every((type) => uploaded.has(type));

  return (
    <section className="rider-verification" aria-labelledby="rider-verification-title">
      <p className="eyebrow">Rider application</p>
      <h1 id="rider-verification-title">Verify your identity</h1>
      <p>
        Upload your documents so the admin can verify your identity. You can start accepting
        deliveries after your application is approved.
      </p>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="verification-status" role="status">
          {notice}
        </p>
      )}
      {!details && !error && <p role="status">Loading your application...</p>}
      {details && (
        <>
          {details.status === 'REJECTED' ? (
            <div className="verification-status">
              <h2>Your application needs changes</h2>
              <p>
                {details.rejectionReason ||
                  'The admin did not approve your application. Review your documents and submit them again.'}
              </p>
              <button
                className="primary-button"
                type="button"
                disabled={Boolean(busy)}
                onClick={() => {
                  setConsent(false);
                  run('reopen', reopenRiderVerification, 'You can now update your documents.');
                }}
              >
                Update and resubmit
              </button>
            </div>
          ) : details.submittedAt ? (
            <div className="verification-status">
              <h2>Waiting for admin approval</h2>
              <p>
                Your documents were submitted. This page will update when the admin reviews your
                application.
              </p>
            </div>
          ) : null}

          <form onSubmit={submit}>
            <div className="form-field">
              <label htmlFor="aadhaar-name">Name as shown on Aadhaar</label>
              <input
                id="aadhaar-name"
                value={name}
                onChange={(event) => setName(event.target.value)}
                maxLength={120}
                required
                disabled={!editable || Boolean(busy)}
                autoComplete="name"
              />
            </div>
            <p className="field-hint">
              Use a masked Aadhaar card that shows only the last four digits. Upload JPG, PNG, or
              PDF files up to 5 MB each. Your documents are visible only to you and admins.
            </p>
            <ul className="verification-list">
              {details.requiredDocuments.map((type) => {
                const item = uploaded.get(type);
                return (
                  <li key={type}>
                    <div>
                      <h2>{DOCUMENT_LABELS[type]}</h2>
                      <p>{busy === type ? 'Uploading...' : item ? 'Uploaded' : 'Required'}</p>
                    </div>
                    {editable && (
                      <div className="form-field">
                        <label htmlFor={`document-${type}`}>
                          {item ? 'Replace' : 'Upload'} {DOCUMENT_LABELS[type].toLowerCase()}
                        </label>
                        <input
                          id={`document-${type}`}
                          type="file"
                          accept={
                            type === 'PHOTO'
                              ? 'image/jpeg,image/png'
                              : 'image/jpeg,image/png,application/pdf'
                          }
                          disabled={Boolean(busy)}
                          onChange={(event) => upload(event, type)}
                        />
                      </div>
                    )}
                    {item && (
                      <VerificationDocument
                        key={`${type}-${item.uploadedAt}-${details.revision}`}
                        userId={user.id}
                        document={item}
                      />
                    )}
                  </li>
                );
              })}
            </ul>
            {editable && (
              <>
                <label className="verification-consent">
                  <input
                    type="checkbox"
                    checked={consent}
                    disabled={Boolean(busy)}
                    onChange={(event) => setConsent(event.target.checked)}
                    required
                  />
                  <span>
                    I confirm that these documents are mine and agree to their use for verifying my
                    rider account.
                  </span>
                </label>
                <button
                  className="primary-button"
                  type="submit"
                  disabled={Boolean(busy) || !allUploaded || !consent || !name.trim()}
                >
                  {busy === 'submit' ? 'Submitting...' : 'Submit for approval'}
                </button>
              </>
            )}
          </form>
        </>
      )}
      <button
        className="secondary-button verification-refresh"
        type="button"
        disabled={Boolean(busy)}
        onClick={refresh}
      >
        Refresh status
      </button>
    </section>
  );
}
