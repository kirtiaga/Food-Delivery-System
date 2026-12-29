import { DashboardWelcome } from './DashboardWelcome.jsx';
import { ProfileMenu } from './ProfileMenu.jsx';
import { ThemeSelector } from './ThemeSelector.jsx';
import { Link, Navigate } from 'react-router-dom';
import { RestaurantCatalog as CatalogPage } from './RestaurantPages.jsx';
import { AdminApplicationsPage } from './AdminApplicationsPage.jsx';
import { HistoryPanel } from './HistoryPanel.jsx';
import { useCity, useAuth } from '../context/appContexts.js';
import { LoadingState } from './SharedLayout.jsx';
import { RiderWorkspace } from './RiderWorkspace.jsx';
import { RestaurantOrdersWorkspace } from './RestaurantOrdersWorkspace.jsx';
import { RestaurantMenuWorkspace } from './RestaurantMenuWorkspace.jsx';

export function HomePage() {
  const { user, loading } = useAuth();
  const { selectedCity, startChangingCity } = useCity();

  if (loading) {
    return <LoadingState />;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (user.role === 'ADMIN') {
    return <AdminApplicationsPage />;
  }

  const descriptions = {
    RIDER: 'Your rider workspace is ready for delivery trips.',
  };

  return (
    <main className="dashboard-page">
      <header className="dashboard-header">
        <Link aria-label="Food Delivery home" className="dashboard-brand" to="/">
          <span className="brand-mark" aria-hidden="true">
            FD
          </span>
          <span>Food Delivery</span>
        </Link>
        <div className="header-actions">
          {user.role === 'CUSTOMER' && (
            <>
              <button className="secondary-button" onClick={startChangingCity} type="button">
                City: {selectedCity} · Change
              </button>
              <Link className="secondary-button button-link" to="/checkout">
                Cart and checkout
              </Link>
              <Link className="secondary-button button-link" to="/orders">
                My orders
              </Link>
            </>
          )}
          <ThemeSelector />
          <ProfileMenu />
        </div>
      </header>
      <DashboardWelcome />
      {user.role === 'CUSTOMER' ? (
        <CatalogPage selectedCity={selectedCity} />
      ) : user.role === 'RESTAURANT' ? (
        <>
          <RestaurantOrdersWorkspace />
          <HistoryPanel role="RESTAURANT" />
          <RestaurantMenuWorkspace />
        </>
      ) : user.role === 'RIDER' ? (
        <RiderWorkspace />
      ) : (
        <section className="welcome-panel">
          <div className="welcome-icon" aria-hidden="true">
            ✓
          </div>
          <p className="eyebrow">You are signed in</p>
          <h1>Welcome, {user.fullName}</h1>
          <p className="intro">{descriptions[user.role]}</p>
          <span className="role-badge">{user.role}</span>
        </section>
      )}
    </main>
  );
}
