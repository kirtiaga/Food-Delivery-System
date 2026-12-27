import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { decideApplication, getApplications } from '../api.js';

export function AdminApplicationsPage({ signOut }) {
  const navigate = useNavigate();
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reviewingId, setReviewingId] = useState(null);
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);

  const loadApplications = useCallback(async (nextOffset = 0) => {
    setLoading(true);
    try {
      const response = await getApplications({ offset: nextOffset });
      setApplications((current) =>
        nextOffset === 0 ? response.applications : [...current, ...response.applications],
      );
      setOffset(nextOffset + response.applications.length);
      setHasMore(response.hasMore);
      setError('');
    } catch (loadError) {
      setError(loadError.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    getApplications()
      .then((response) => {
        if (active) {
          setApplications(response.applications);
          setOffset(response.applications.length);
          setHasMore(response.hasMore);
          setError('');
        }
      })
      .catch((loadError) => {
        if (active) {
          setError(loadError.message);
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  async function reviewApplication(userId, decision) {
    setReviewingId(userId);
    setError('');
    try {
      await decideApplication(userId, decision);
      setApplications((current) => current.filter((application) => application.user.id !== userId));
      setOffset((current) => Math.max(0, current - 1));
    } catch (reviewError) {
      setError(reviewError.message);
    } finally {
      setReviewingId(null);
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
        {loading ? (
          <p role="status">Loading applications...</p>
        ) : applications.length === 0 && error ? (
          <button className="secondary-button" onClick={() => loadApplications()} type="button">
            Try again
          </button>
        ) : applications.length === 0 ? (
          <p className="empty-state">There are no pending applications.</p>
        ) : (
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
                    disabled={reviewingId === application.user.id}
                    onClick={() => reviewApplication(application.user.id, 'APPROVE')}
                  >
                    Approve
                  </button>
                  <button
                    className="secondary-button"
                    disabled={reviewingId === application.user.id}
                    onClick={() => reviewApplication(application.user.id, 'REJECT')}
                  >
                    Reject
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
        {hasMore && !loading && (
          <button
            className="secondary-button refresh-button"
            onClick={() => loadApplications(offset)}
          >
            Load more applications
          </button>
        )}
        <button className="secondary-button refresh-button" onClick={() => loadApplications()}>
          Refresh applications
        </button>
      </section>
    </main>
  );
}
