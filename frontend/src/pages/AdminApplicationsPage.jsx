import { NewAccountTab } from './NewAccountTab.jsx';
import { ThemeSelector } from './ThemeSelector.jsx';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { decideApplication, getApplication, getApplications } from '../api.js';
import { VerificationDocument } from './VerificationDocument.jsx';
import { DOCUMENT_LABELS } from './verificationDocuments.js';
import './verification.css';

const ROLES = [
  { value: 'RIDER', label: 'Riders' },
  { value: 'RESTAURANT', label: 'Restaurants' },
];
const STATUSES = [
  { value: 'PENDING', label: 'Pending' },
  { value: 'APPROVED', label: 'Approved' },
  { value: 'REJECTED', label: 'Rejected' },
];

function formatDate(value) {
  if (!value) return '';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleString();
}

function Tabs({ id, label, options, value, onChange, disabled, secondary = false }) {
  function handleKeyDown(event, index) {
    let next;
    if (event.key === 'ArrowRight') next = (index + 1) % options.length;
    else if (event.key === 'ArrowLeft') next = (index - 1 + options.length) % options.length;
    else if (event.key === 'Home') next = 0;
    else if (event.key === 'End') next = options.length - 1;
    else return;
    event.preventDefault();
    if (disabled) return;
    onChange(options[next].value);
    document.getElementById(`${id}-${options[next].value}`)?.focus();
  }

  return (
    <div
      className={secondary ? 'application-tabs application-status-tabs' : 'application-tabs'}
      role="tablist"
      aria-label={label}
    >
      {options.map((option, index) => (
        <button
          key={option.value}
          id={`${id}-${option.value}`}
          type="button"
          role="tab"
          aria-selected={value === option.value}
          aria-controls="application-panel"
          tabIndex={value === option.value ? 0 : -1}
          disabled={disabled}
          onClick={() => onChange(option.value)}
          onKeyDown={(event) => handleKeyDown(event, index)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

function statusLabel(status) {
  return STATUSES.find((item) => item.value === status)?.label || status;
}

function vehicleLabel(vehicle) {
  return vehicle.charAt(0) + vehicle.slice(1).toLowerCase();
}

function ApplicationSummary({ application, status, disabled, onOpen }) {
  const rider = application.user.role === 'RIDER';
  return (
    <article className="application-summary">
      <button
        type="button"
        className="application-summary-button"
        id={`application-open-${application.user.id}`}
        disabled={disabled}
        onClick={() => onOpen(application.user.id)}
        aria-label={`View details for ${application.user.fullName}`}
      >
        <span className="application-summary-content">
          <span className="application-summary-name">
            {!rider && application.restaurant
              ? application.restaurant.name
              : application.user.fullName}
          </span>
          {!rider && application.restaurant && <span>{application.user.fullName}</span>}
          <span>{application.user.email}</span>
        </span>
        <span className="application-summary-meta">
          <span className={`application-status status-${status.toLowerCase()}`}>
            {statusLabel(status)}
          </span>
          <span className="application-summary-link">View details →</span>
        </span>
      </button>
    </article>
  );
}

function ApplicationDetail({ userId, disabled, onReview, onBack }) {
  const [application, setApplication] = useState(null);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const backRef = useRef(null);

  useEffect(() => {
    let active = true;
    getApplication(userId)
      .then((response) => {
        if (active) setApplication(response.application);
      })
      .catch((failure) => {
        if (active) setError(failure.message);
      });
    return () => {
      active = false;
    };
  }, [userId, attempt]);

  useEffect(() => {
    backRef.current?.focus();
  }, []);

  return (
    <section className="application-detail-view" aria-label="Application details">
      <div className="application-detail-toolbar">
        <button
          ref={backRef}
          type="button"
          className="secondary-button"
          disabled={disabled}
          onClick={onBack}
        >
          ← Back to applications
        </button>
        <button
          type="button"
          className="secondary-button"
          disabled={disabled}
          onClick={() => {
            setApplication(null);
            setError('');
            setAttempt((current) => current + 1);
          }}
        >
          Refresh details
        </button>
      </div>
      {error ? (
        <p className="form-error" role="alert">
          {error}
        </p>
      ) : application ? (
        <ApplicationCard
          key={`${application.user.id}-${application.verification?.revision || 0}-${attempt}`}
          application={application}
          status={application.status}
          disabled={disabled}
          onReview={onReview}
        />
      ) : (
        <p role="status">Loading application details...</p>
      )}
    </section>
  );
}

function ApplicationCard({ application, status, disabled, onReview }) {
  const headingRef = useRef(null);
  useEffect(() => {
    headingRef.current?.focus();
  }, []);
  const [verified, setVerified] = useState(false);
  const [reason, setReason] = useState('');
  const [rejecting, setRejecting] = useState(false);
  const rider = application.user.role === 'RIDER';
  const verification = application.verification;
  const documents = new Map((verification?.documents || []).map((item) => [item.type, item]));
  const pending = status === 'PENDING';
  const history = application.reviews || (application.review ? [application.review] : []);

  function decide(decision) {
    const details = {};
    if (rider) {
      details.revision = verification?.revision || 0;
      if (decision === 'APPROVE') details.identityVerified = verified;
    }
    if (decision === 'REJECT' && reason.trim()) details.reason = reason.trim();
    onReview(application.user.id, decision, details);
  }

  return (
    <article className="application-card review-card">
      <div>
        <div className="application-summary-badges">
          <span className="role-badge">{rider ? 'RIDER' : 'RESTAURANT'}</span>
          <span className={`application-status status-${status.toLowerCase()}`}>
            {statusLabel(status)}
          </span>
        </div>
        <h2 ref={headingRef} tabIndex={-1} id="application-detail-title">
          {application.user.fullName}
        </h2>
      </div>

      <div className="review-verification">
        <h3>Personal information</h3>
        <dl className="verification-names">
          <div>
            <dt>Full name</dt>
            <dd>{application.user.fullName}</dd>
          </div>
          <div>
            <dt>Email address</dt>
            <dd>{application.user.email}</dd>
          </div>
          <div>
            <dt>Phone number</dt>
            <dd>{application.user.phone || 'Not provided'}</dd>
          </div>
          <div>
            <dt>Account ID</dt>
            <dd>{application.user.id}</dd>
          </div>
          <div>
            <dt>Registered</dt>
            <dd>{formatDate(application.createdAt) || 'Not recorded'}</dd>
          </div>
          {typeof application.user.isActive === 'boolean' && (
            <div>
              <dt>Account status</dt>
              <dd>{application.user.isActive ? 'Active' : 'Inactive'}</dd>
            </div>
          )}
          {rider && (
            <div>
              <dt>Vehicle type</dt>
              <dd>
                {application.vehicleType ? vehicleLabel(application.vehicleType) : 'Not provided'}
              </dd>
            </div>
          )}
        </dl>
      </div>

      {!rider && (
        <div className="review-verification">
          <h3>Restaurant information</h3>
          {application.restaurant ? (
            <dl className="verification-names">
              <div>
                <dt>Restaurant name</dt>
                <dd>{application.restaurant.name}</dd>
              </div>
              <div>
                <dt>Address</dt>
                <dd>{application.restaurant.address}</dd>
              </div>
              <div>
                <dt>City</dt>
                <dd>{application.restaurant.city}</dd>
              </div>
              <div>
                <dt>State or province</dt>
                <dd>{application.restaurant.stateProvince}</dd>
              </div>
              {application.restaurant.countryCode && (
                <div>
                  <dt>Country</dt>
                  <dd>
                    {application.restaurant.countryCode === 'IN'
                      ? 'India'
                      : application.restaurant.countryCode}
                  </dd>
                </div>
              )}
              {typeof application.restaurant.isActive === 'boolean' && (
                <div>
                  <dt>Restaurant status</dt>
                  <dd>{application.restaurant.isActive ? 'Active' : 'Inactive'}</dd>
                </div>
              )}
            </dl>
          ) : (
            <p>Restaurant details are unavailable.</p>
          )}
        </div>
      )}

      {rider && verification && (
        <div className="review-verification">
          <h3>Identity verification</h3>
          {verification.aadhaarName ? (
            <dl className="verification-names">
              <div>
                <dt>Registered name</dt>
                <dd>{application.user.fullName}</dd>
              </div>
              <div>
                <dt>Name on Aadhaar</dt>
                <dd>{verification.aadhaarName}</dd>
              </div>
            </dl>
          ) : null}
          {verification.submittedAt && (
            <p>Documents submitted: {formatDate(verification.submittedAt)}</p>
          )}
          {verification.nameMatches === false && (
            <p className="verification-warning">
              The registered name and Aadhaar name are different. Check the Aadhaar card carefully.
            </p>
          )}
          {pending && !verification.complete && (
            <p className="verification-warning">
              Waiting for the rider to submit all required documents.
            </p>
          )}
          {!pending && documents.size === 0 && (
            <p>No verification documents were recorded for this earlier application.</p>
          )}
          {(pending || documents.size > 0) && (
            <ul className="verification-list admin-verification-list">
              {verification.requiredDocuments.map((type) => (
                <li key={type}>
                  <strong>{DOCUMENT_LABELS[type]}</strong>
                  {documents.has(type) ? (
                    <VerificationDocument
                      key={`${type}-${documents.get(type).uploadedAt}`}
                      userId={application.user.id}
                      document={documents.get(type)}
                    />
                  ) : (
                    <span>Not uploaded</span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {!pending && (
        <div className="review-history">
          <h3>Review history</h3>
          {history.length > 0 ? (
            <ul>
              {history.map((review, index) => (
                <li key={review.id || index}>
                  <strong>{review.decision === 'APPROVED' ? 'Approved' : 'Rejected'}</strong>
                  {' on '}
                  {formatDate(review.reviewedAt)}
                  {review.reviewedBy && ` by ${review.reviewedBy}`}
                  {review.aadhaarName && <p>Aadhaar name: {review.aadhaarName}</p>}
                  {review.reason && <p>Reason: {review.reason}</p>}
                </li>
              ))}
            </ul>
          ) : (
            <p>
              This application was {status === 'APPROVED' ? 'approved' : 'rejected'} before review
              history was recorded.
            </p>
          )}
        </div>
      )}

      {pending && history.length > 0 && (
        <div className="review-history">
          <h3>Previous reviews</h3>
          <ul>
            {history.map((review, index) => (
              <li key={review.id || index}>
                <strong>{review.decision === 'APPROVED' ? 'Approved' : 'Rejected'}</strong>
                {' on '}
                {formatDate(review.reviewedAt)}
                {review.reviewedBy && ` by ${review.reviewedBy}`}
                {review.reason && <p>Reason: {review.reason}</p>}
              </li>
            ))}
          </ul>
        </div>
      )}

      {pending && (
        <>
          {rider && verification?.complete && (
            <label className="verification-consent">
              <input
                type="checkbox"
                checked={verified}
                disabled={disabled}
                onChange={(event) => setVerified(event.target.checked)}
              />
              <span>
                I have compared the rider's name and photo with their Aadhaar card and verified all
                required documents.
              </span>
            </label>
          )}
          {rejecting ? (
            <div className="rejection-form">
              <label htmlFor={`reject-reason-${application.user.id}`}>
                Reason for rejection (optional)
              </label>
              <textarea
                id={`reject-reason-${application.user.id}`}
                value={reason}
                maxLength={500}
                rows={3}
                disabled={disabled}
                onChange={(event) => setReason(event.target.value)}
                placeholder="Explain what the applicant needs to change"
              />
              <div className="application-actions">
                <button
                  className="primary-button"
                  type="button"
                  disabled={disabled}
                  onClick={() => decide('REJECT')}
                >
                  Confirm rejection
                </button>
                <button
                  className="secondary-button"
                  type="button"
                  disabled={disabled}
                  onClick={() => setRejecting(false)}
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <div className="application-actions">
              <button
                className="primary-button"
                type="button"
                disabled={disabled || (rider && (!verification?.complete || !verified))}
                onClick={() => decide('APPROVE')}
              >
                Approve
              </button>
              <button
                className="secondary-button"
                type="button"
                disabled={disabled}
                onClick={() => setRejecting(true)}
              >
                Reject
              </button>
            </div>
          )}
        </>
      )}
    </article>
  );
}

function ApplicationsList({ role, status, onReviewingChange }) {
  const [selectedId, setSelectedId] = useState(null);
  const returnFocus = useRef(null);
  const [error, setError] = useState('');
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);
  const [reviewing, setReviewing] = useState(false);
  const [notice, setNotice] = useState('');
  const reviewInFlight = useRef(false);
  const loadInFlight = useRef(false);
  const [hasMore, setHasMore] = useState(false);

  const loadApplications = useCallback(
    async (nextOffset = 0) => {
      if (loadInFlight.current || reviewInFlight.current) return;
      loadInFlight.current = true;
      setLoading(true);
      setLoadingMore(nextOffset > 0);
      setError('');
      try {
        const response = await getApplications({ offset: nextOffset, role, status });
        setApplications((current) =>
          nextOffset === 0 ? response.applications : [...current, ...response.applications],
        );
        setHasMore(response.hasMore);
        setLoadFailed(false);
        setError('');
      } catch (loadError) {
        setError(loadError.message);
        setLoadFailed(true);
      } finally {
        loadInFlight.current = false;
        setLoading(false);
        setLoadingMore(false);
      }
    },
    [role, status],
  );

  useEffect(() => {
    const initialLoad = window.setTimeout(loadApplications, 0);
    return () => window.clearTimeout(initialLoad);
  }, [loadApplications]);

  useEffect(() => {
    if (selectedId === null && returnFocus.current !== null) {
      const target = document.getElementById(`application-open-${returnFocus.current}`);
      returnFocus.current = null;
      if (target) target.focus();
      else document.getElementById('application-panel')?.focus();
    }
  }, [selectedId]);

  function openApplication(userId) {
    setError('');
    setNotice('');
    setSelectedId(userId);
  }

  function closeApplication() {
    returnFocus.current = selectedId;
    setSelectedId(null);
    setError('');
  }

  async function reviewApplication(userId, decision, details) {
    if (reviewInFlight.current || loadInFlight.current) return;
    reviewInFlight.current = true;
    setReviewing(true);
    onReviewingChange(true);
    setError('');
    setNotice('');
    try {
      await decideApplication(userId, decision, details);
      const application = applications.find((item) => item.user.id === userId);
      setApplications((current) => current.filter((item) => item.user.id !== userId));
      returnFocus.current = userId;
      setSelectedId(null);
      setNotice(
        `${application?.user.fullName || 'Application'} ${
          decision === 'APPROVE' ? 'approved' : 'rejected'
        }.`,
      );
    } catch (reviewError) {
      setError(reviewError.message);
    } finally {
      reviewInFlight.current = false;
      setReviewing(false);
      onReviewingChange(false);
    }
  }

  return (
    <>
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
      {selectedId !== null && (
        <ApplicationDetail
          key={selectedId}
          userId={selectedId}
          disabled={reviewing || loading}
          onReview={reviewApplication}
          onBack={closeApplication}
        />
      )}
      <div hidden={selectedId !== null}>
        {loading && applications.length === 0 && !loadingMore ? (
          <p role="status">Loading applications...</p>
        ) : applications.length === 0 && loadFailed ? (
          <button
            className="secondary-button"
            onClick={() => loadApplications()}
            disabled={loading || reviewing}
            type="button"
          >
            Try again
          </button>
        ) : !loading && !error && applications.length === 0 && !hasMore ? (
          <p className="empty-state">
            {status === 'PENDING'
              ? 'There are no pending applications.'
              : `There are no ${status.toLowerCase()} applications.`}
          </p>
        ) : applications.length > 0 ? (
          <div className="application-list">
            {applications.map((application) => (
              <ApplicationSummary
                key={application.user.id}
                application={application}
                status={status}
                disabled={reviewing || loading}
                onOpen={openApplication}
              />
            ))}
          </div>
        ) : null}
        {hasMore && (
          <button
            className="secondary-button refresh-button"
            disabled={loading || reviewing}
            onClick={() => loadApplications(applications.length)}
          >
            {loadingMore ? 'Loading more applications...' : 'Load more applications'}
          </button>
        )}
        <button
          className="secondary-button refresh-button"
          disabled={loading || reviewing}
          onClick={() => loadApplications()}
        >
          Refresh applications
        </button>
      </div>
    </>
  );
}

export function AdminApplicationsPage({ signOut }) {
  const navigate = useNavigate();
  const [role, setRole] = useState('RIDER');
  const [status, setStatus] = useState('PENDING');
  const [reviewing, setReviewing] = useState(false);
  const [error, setError] = useState('');

  function changeRole(next) {
    setRole(next);
  }

  function changeStatus(next) {
    setStatus(next);
  }

  async function handleSignOut() {
    try {
      await signOut();
      navigate('/login');
    } catch (signOutError) {
      setError(signOutError.message);
    }
  }

  return (
    <main className="dashboard-page">
      <header className="dashboard-header">
        <div className="dashboard-brand">
          <span className="brand-mark" aria-hidden="true">
            FD
          </span>
          <span>Administrator review</span>
        </div>
        <div className="header-actions">
          <NewAccountTab />
          <ThemeSelector />
          <button className="secondary-button" onClick={handleSignOut}>
            Sign out
          </button>
        </div>
      </header>
      <section className="admin-panel">
        <p className="eyebrow">Onboarding</p>
        <h1>Applications</h1>
        <p className="intro">
          Review new rider and restaurant applications and see previous decisions.
        </p>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <Tabs
          id="application-role"
          label="Application type"
          options={ROLES}
          value={role}
          onChange={changeRole}
          disabled={reviewing}
        />
        <Tabs
          id="application-status"
          label="Application status"
          options={STATUSES}
          value={status}
          onChange={changeStatus}
          disabled={reviewing}
          secondary
        />
        <div
          id="application-panel"
          role="tabpanel"
          tabIndex={-1}
          aria-labelledby={`application-role-${role} application-status-${status}`}
        >
          <ApplicationsList
            key={`${role}-${status}`}
            role={role}
            status={status}
            onReviewingChange={setReviewing}
          />
        </div>
      </section>
    </main>
  );
}
