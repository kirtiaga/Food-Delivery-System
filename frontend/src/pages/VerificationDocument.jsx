import { useEffect, useRef, useState } from 'react';
import { getVerificationDocument } from '../api.js';

import { DOCUMENT_LABELS } from './verificationDocuments.js';

export function VerificationDocument({ userId, document }) {
  const [preview, setPreview] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const urlRef = useRef(null);
  const mounted = useRef(true);
  const label = DOCUMENT_LABELS[document.type] || document.type;

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      if (urlRef.current) URL.revokeObjectURL(urlRef.current);
      urlRef.current = null;
    };
  }, []);

  function closePreview() {
    if (urlRef.current) URL.revokeObjectURL(urlRef.current);
    urlRef.current = null;
    setPreview(null);
  }

  async function openPreview() {
    setLoading(true);
    setError('');
    try {
      const blob = await getVerificationDocument(userId, document.type);
      if (!mounted.current) return;
      const url = URL.createObjectURL(blob);
      urlRef.current = url;
      setPreview({ url, type: document.contentType });
    } catch (failure) {
      if (mounted.current) setError(failure.message);
    } finally {
      if (mounted.current) setLoading(false);
    }
  }

  return (
    <div className="verification-document">
      {preview ? (
        <>
          <button className="secondary-button" type="button" onClick={closePreview}>
            Hide {label.toLowerCase()}
          </button>
          {preview.type === 'application/pdf' ? (
            <a
              className="verification-download"
              href={preview.url}
              download={`${document.type.toLowerCase()}.pdf`}
            >
              Download {label.toLowerCase()} PDF
            </a>
          ) : (
            <img className="verification-preview" src={preview.url} alt={label} />
          )}
        </>
      ) : (
        <button
          className="secondary-button"
          type="button"
          disabled={loading}
          onClick={openPreview}
          aria-label={`View ${label.toLowerCase()}`}
        >
          {loading ? 'Loading document...' : 'View document'}
        </button>
      )}
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
