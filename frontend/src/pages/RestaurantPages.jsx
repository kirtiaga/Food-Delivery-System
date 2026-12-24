import { useCallback, useEffect, useState } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';

import { getRestaurantMenu, getRestaurants } from '../api.js';

export function RestaurantCatalog() {
  const [restaurants, setRestaurants] = useState([]);
  const [cityFilter, setCityFilter] = useState('');
  const [appliedCity, setAppliedCity] = useState('');
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState('');

  const applyRestaurantPage = useCallback((response, nextOffset) => {
    setRestaurants((current) =>
      nextOffset > 0 ? [...current, ...response.restaurants] : response.restaurants,
    );
    setOffset(nextOffset + response.restaurants.length);
    setHasMore(response.pagination.hasMore);
  }, []);

  const requestRestaurants = useCallback(
    async (nextOffset = 0, city = '') => {
      try {
        const response = await getRestaurants({ limit: 20, offset: nextOffset, city });
        applyRestaurantPage(response, nextOffset);
        setError('');
      } catch (loadError) {
        setError(loadError.message);
      } finally {
        setLoading(false);
        setLoadingMore(false);
      }
    },
    [applyRestaurantPage],
  );

  const loadRestaurants = useCallback(
    (nextOffset = 0, city = '') => {
      const append = nextOffset > 0;
      setLoading(!append);
      setLoadingMore(append);
      setError('');
      return requestRestaurants(nextOffset, city);
    },
    [requestRestaurants],
  );

  const applyCity = useCallback(
    (city) => {
      const normalizedCity = city.trim();
      setAppliedCity(normalizedCity);
      setRestaurants([]);
      setOffset(0);
      setHasMore(false);
      loadRestaurants(0, normalizedCity);
    },
    [loadRestaurants],
  );

  useEffect(() => {
    Promise.resolve().then(() => requestRestaurants());
  }, [requestRestaurants]);

  return (
    <section aria-labelledby="restaurant-catalog-heading" className="catalog-section">
      <div className="catalog-heading">
        <div>
          <p className="eyebrow">Discover</p>
          <h2 id="restaurant-catalog-heading">Explore restaurants</h2>
        </div>
      </div>
      {error && (
        <div className="catalog-error">
          <p className="form-error" role="alert">
            {error}
          </p>
          <button
            className="secondary-button"
            disabled={loading || loadingMore}
            onClick={() => loadRestaurants(offset, appliedCity)}
            type="button"
          >
            Retry
          </button>
        </div>
      )}
      <form
        className="catalog-filter"
        onSubmit={(event) => {
          event.preventDefault();
          applyCity(cityFilter);
        }}
      >
        <label htmlFor="restaurant-city-filter">Filter by city</label>
        <input
          autoComplete="address-level2"
          id="restaurant-city-filter"
          maxLength="100"
          onChange={(event) => setCityFilter(event.target.value)}
          placeholder="Type a city name"
          value={cityFilter}
        />
        <button className="secondary-button" disabled={loading || loadingMore} type="submit">
          Search
        </button>
        {(cityFilter || appliedCity) && (
          <button
            className="secondary-button"
            disabled={loading || loadingMore}
            onClick={() => {
              setCityFilter('');
              applyCity('');
            }}
            type="button"
          >
            Clear
          </button>
        )}
      </form>
      {appliedCity && <p className="catalog-result-context">Restaurants in {appliedCity}</p>}
      {loading ? (
        <p className="catalog-status" role="status">
          Loading restaurants...
        </p>
      ) : restaurants.length === 0 && !error ? (
        <p className="empty-state">No restaurants are currently available.</p>
      ) : (
        <>
          <div className="restaurant-grid">
            {restaurants.map((restaurant) => (
              <article className="restaurant-card" key={restaurant.id}>
                <p className="restaurant-location">
                  {restaurant.city}, {restaurant.stateProvince}
                </p>
                <h3>{restaurant.name}</h3>
                <p className="restaurant-address">{restaurant.address}</p>
                <Link className="menu-link" to={`/restaurants/${restaurant.id}`}>
                  View menu
                </Link>
              </article>
            ))}
          </div>
          {hasMore && (
            <button
              className="secondary-button load-more-button"
              disabled={loadingMore}
              onClick={() => loadRestaurants(offset, appliedCity)}
              type="button"
            >
              {loadingMore ? 'Loading...' : 'Load more restaurants'}
            </button>
          )}
        </>
      )}
    </section>
  );
}

export function RestaurantMenuPage({ user, sessionLoading }) {
  const { restaurantId } = useParams();
  const [menu, setMenu] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!user || user.role !== 'CUSTOMER') {
      return undefined;
    }

    let active = true;
    getRestaurantMenu(restaurantId)
      .then((response) => {
        if (active) {
          setMenu(response);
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
  }, [restaurantId, user]);

  async function retryMenu() {
    setLoading(true);
    setError('');
    try {
      setMenu(await getRestaurantMenu(restaurantId));
    } catch (loadError) {
      setError(loadError.message);
    } finally {
      setLoading(false);
    }
  }

  if (sessionLoading) {
    return (
      <main className="loading-state" aria-live="polite">
        Restoring your session...
      </main>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (user.role !== 'CUSTOMER') {
    return <Navigate to="/" replace />;
  }

  return (
    <main className="dashboard-page">
      <header className="dashboard-header">
        <Link aria-label="Food Delivery home" className="dashboard-brand" to="/">
          <span className="brand-mark" aria-hidden="true">
            FD
          </span>
          <span>Food Delivery</span>
        </Link>
        <Link className="secondary-button button-link" to="/">
          All restaurants
        </Link>
      </header>
      <section aria-labelledby="restaurant-menu-heading" className="menu-panel">
        {loading ? (
          <p className="catalog-status" role="status">
            Loading menu...
          </p>
        ) : error ? (
          <div className="catalog-error">
            <p className="form-error" role="alert">
              {error}
            </p>
            <button className="secondary-button" onClick={retryMenu} type="button">
              Retry
            </button>
          </div>
        ) : (
          <>
            <p className="eyebrow">
              {menu.restaurant.city}, {menu.restaurant.stateProvince}
            </p>
            <h1 id="restaurant-menu-heading">{menu.restaurant.name}</h1>
            <p className="restaurant-address">{menu.restaurant.address}</p>
            <h2>Menu</h2>
            {menu.items.length === 0 ? (
              <p className="empty-state">This restaurant has no menu items available yet.</p>
            ) : (
              <div className="menu-list">
                {menu.items.map((item) => (
                  <article className="menu-item-card" key={item.id}>
                    <div>
                      <h3>{item.name}</h3>
                      {item.description && <p>{item.description}</p>}
                    </div>
                    <div className="menu-item-details">
                      <strong>
                        {new Intl.NumberFormat('en-IN', {
                          style: 'currency',
                          currency: 'INR',
                        }).format(Number(item.price))}
                      </strong>
                      <span className={item.available ? 'availability available' : 'availability'}>
                        {item.available ? 'Available' : 'Currently unavailable'}
                      </span>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </>
        )}
      </section>
    </main>
  );
}
