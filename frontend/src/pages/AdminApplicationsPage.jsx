import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { decideApplication, getApplications } from '../api.js';

export function AdminApplicationsPage({ signOut }) {
  const navigate = useNavigate();
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState('');
  const [loadFailed, setLoadFailed] = useState(false);
  const [reviewing, setReviewing] = useState(false);
  const reviewInFlight = useRef(false);
  const loadInFlight = useRef(false);
  const [hasMore, setHasMore] = useState(false);

  const loadApplications = useCallback(async (nextOffset = 0) => {
    if (loadInFlight.current || reviewInFlight.current) return;
    loadInFlight.current = true;
    setLoading(true);
    setLoadingMore(nextOffset > 0);
    setError('');
    try {
      const response = await getApplications({ offset: nextOffset });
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
  }, []);

  useEffect(() => {
    const initialLoad = window.setTimeout(loadApplications, 0);
    return () => window.clearTimeout(initialLoad);
  }, [loadApplications]);

  async function reviewApplication(userId, decision) {
    if (reviewInFlight.current || loadInFlight.current) return;
    reviewInFlight.current = true;
    setReviewing(true);
    setError('');
    try {
      await decideApplication(userId, decision);
      setApplications((current) => current.filter((application) => application.user.id !== userId));
    } catch (reviewError) {
      setError(reviewError.message);
    } finally {
      reviewInFlight.current = false;
      setReviewing(false);
    }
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
        <button className="secondary-button" onClick={handleSignOut}>
          Sign out
        </button>
      </header>
      <section className="admin-panel">
        <p className="eyebrow">Onboarding</p>
        <h1>Pending applications</h1>
        <p className="intro">Review rider and restaurant applications before enabling access.</p>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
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
          <p className="empty-state">There are no pending applications.</p>
        ) : applications.length > 0 ? (
          <div className="application-list">
            {applications.map((application) => (
              <article className="application-card" key={application.user.id}>
                <div>
                  <span className="role-badge">{application.user.role}</span>
                  <h2>{application.user.fullName}</h2>
                  <p>{application.user.email}</p>
                  <p>{application.user.phone}</p>
                  {application.vehicleType && <p>Vehicle: {application.vehicleType}</p>}
                  {application.restaurant && (
                    <div className="application-details">
                      <strong>{application.restaurant.name}</strong>
                      <span>{application.restaurant.address}</span>
                      <span>
                        {application.restaurant.city}, {application.restaurant.stateProvince}
                      </span>
                    </div>
                  )}
                </div>
                <div className="application-actions">
                  <button
                    className="primary-button"
                    disabled={reviewing || loading}
                    onClick={() => reviewApplication(application.user.id, 'APPROVE')}
                  >
                    Approve
                  </button>
                  <button
                    className="secondary-button"
                    disabled={reviewing || loading}
                    onClick={() => reviewApplication(application.user.id, 'REJECT')}
                  >
                    Reject
                  </button>
                </div>
              </article>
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
      </section>
    </main>
  );
}
