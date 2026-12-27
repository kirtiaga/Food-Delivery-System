import { NewAccountTab } from './NewAccountTab.jsx';
import { SignOutButton } from './SignOutButton.jsx';
import { ThemeSelector } from './ThemeSelector.jsx';
import './order-menu-ui.css';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';

import {
  addCartItem,
  getCustomerCart,
  getRestaurantMenu,
  getRestaurants,
  removeCartItem,
  updateCartItem,
} from '../api.js';

export function RestaurantCatalog({ selectedCity = '' }) {
  const [restaurants, setRestaurants] = useState([]);
  const [cityFilter, setCityFilter] = useState(selectedCity);
  const [appliedCity, setAppliedCity] = useState(selectedCity);
  const [search, setSearch] = useState('');
  const [appliedSearch, setAppliedSearch] = useState('');
  const requestId = useRef(0);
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
    async (nextOffset = 0, city = '', query = '') => {
      const currentRequest = ++requestId.current;
      try {
        const response = await getRestaurants({
          limit: 20,
          offset: nextOffset,
          city,
          ...(query ? { q: query } : {}),
        });
        if (currentRequest !== requestId.current) return;
        applyRestaurantPage(response, nextOffset);
        setError('');
      } catch (loadError) {
        if (currentRequest === requestId.current) setError(loadError.message);
      } finally {
        if (currentRequest === requestId.current) {
          setLoading(false);
          setLoadingMore(false);
        }
      }
    },
    [applyRestaurantPage],
  );

  const loadRestaurants = useCallback(
    (nextOffset = 0, city = '', query = '') => {
      const append = nextOffset > 0;
      setLoading(!append);
      setLoadingMore(append);
      setError('');
      return requestRestaurants(nextOffset, city, query);
    },
    [requestRestaurants],
  );

  const applyFilters = useCallback(
    (city, query) => {
      const normalizedCity = city.trim();
      const normalizedQuery = query.trim();
      setAppliedCity(normalizedCity);
      setAppliedSearch(normalizedQuery);
      setRestaurants([]);
      setOffset(0);
      setHasMore(false);
      loadRestaurants(0, normalizedCity, normalizedQuery);
    },
    [loadRestaurants],
  );

  useEffect(() => {
    Promise.resolve().then(() => requestRestaurants(0, selectedCity));
  }, [requestRestaurants, selectedCity]);

  const retryOffset = restaurants.length > 0 ? offset : 0;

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
            onClick={() => loadRestaurants(retryOffset, appliedCity, appliedSearch)}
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
          applyFilters(cityFilter, search);
        }}
      >
        <div className="catalog-filter-field catalog-search-field">
          <label htmlFor="restaurant-search">Search restaurants or dishes</label>
          <input
            id="restaurant-search"
            maxLength="100"
            onChange={(event) => setSearch(event.target.value)}
            placeholder="For example, paneer or pizza"
            type="search"
            value={search}
          />
        </div>
        <div className="catalog-filter-field">
          <label htmlFor="restaurant-city-filter">Filter by city</label>
          <input
            autoComplete="address-level2"
            id="restaurant-city-filter"
            maxLength="100"
            onChange={(event) => setCityFilter(event.target.value)}
            placeholder="Type a city name"
            value={cityFilter}
          />
        </div>
        <div className="catalog-filter-actions">
          <button className="primary-button" disabled={loading || loadingMore} type="submit">
            Search
          </button>
          {(cityFilter || appliedCity || search || appliedSearch) && (
            <button
              className="secondary-button"
              disabled={loading || loadingMore}
              onClick={() => {
                setCityFilter('');
                setSearch('');
                applyFilters('', '');
              }}
              type="button"
            >
              Clear
            </button>
          )}
        </div>
      </form>
      {(appliedCity || appliedSearch) && (
        <p className="catalog-result-context">
          Restaurants{appliedCity ? ` in ${appliedCity}` : ''}
          {appliedSearch ? ` matching “${appliedSearch}”` : ''}
        </p>
      )}
      {loading ? (
        <p className="catalog-status" role="status">
          Loading restaurants...
        </p>
      ) : restaurants.length === 0 && !error ? (
        <p className="empty-state">
          {appliedSearch
            ? 'No restaurants or dishes match your search. Try a different search.'
            : 'No restaurants are currently available.'}
        </p>
      ) : (
        <>
          <div className="restaurant-grid">
            {restaurants.map((restaurant) => (
              <article className="restaurant-card" key={restaurant.id}>
                <p className="restaurant-location">
                  {restaurant.city}, {restaurant.stateProvince}
                </p>
                <h3>{restaurant.name}</h3>
                {restaurant.reviewCount > 0 ? (
                  <p className="restaurant-rating">
                    <span aria-hidden="true">★</span>{' '}
                    <span className="sr-only">Rated out of 5:</span>{' '}
                    <strong>{Number(restaurant.averageRating).toFixed(1)}</strong>
                    {' · '}
                    {restaurant.reviewCount} {restaurant.reviewCount === 1 ? 'review' : 'reviews'}
                  </p>
                ) : (
                  <p className="restaurant-rating restaurant-rating-empty">No reviews yet</p>
                )}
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
              onClick={() => loadRestaurants(offset, appliedCity, appliedSearch)}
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

export function RestaurantMenuPage({ user, sessionLoading, selectedCity = '', onChangeCity }) {
  const { restaurantId } = useParams();
  const [menu, setMenu] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [cart, setCart] = useState(null);
  const [cartError, setCartError] = useState('');
  const [cartLoading, setCartLoading] = useState(true);
  const [cartLoadError, setCartLoadError] = useState('');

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

    getCustomerCart()
      .then((response) => {
        if (active) {
          setCart(response.cart);
          setCartLoadError('');
        }
      })
      .catch((loadError) => {
        if (active) setCartLoadError(loadError.message);
      })
      .finally(() => {
        if (active) setCartLoading(false);
      });

    return () => {
      active = false;
    };
  }, [restaurantId, user]);

  async function retryMenu() {
    setLoading(true);
    setError('');
    try {
      const response = await getRestaurantMenu(restaurantId);
      setMenu(response);
    } catch (loadError) {
      setError(loadError.message);
    } finally {
      setLoading(false);
    }
  }

  async function retryCart() {
    setCartLoading(true);
    setCartLoadError('');
    try {
      const response = await getCustomerCart();
      setCart(response.cart);
    } catch (loadError) {
      setCartLoadError(loadError.message);
    } finally {
      setCartLoading(false);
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
    return <Navigate to="/login" replace state={{ routeAccessIssue: 'forbidden' }} />;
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
        <div className="header-actions">
          <button className="secondary-button" onClick={onChangeCity} type="button">
            City: {selectedCity || 'Any'} · Change
          </button>
          <Link className="secondary-button button-link" to="/checkout">
            Cart and checkout
          </Link>
          <Link className="secondary-button button-link" to="/orders">
            My orders
          </Link>
          <Link className="secondary-button button-link" to="/">
            All restaurants
          </Link>
          <NewAccountTab />
          <ThemeSelector />
          <SignOutButton />
        </div>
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
                      {item.available && (
                        <AddToCartButton
                          restaurantId={menu.restaurant.id}
                          item={item}
                          cart={cart}
                          cartLoading={cartLoading}
                          cartLoadError={cartLoadError}
                          setCart={setCart}
                          onError={setCartError}
                        />
                      )}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </>
        )}
      </section>
      {cartLoadError && (
        <div className="catalog-error" role="alert">
          <p className="form-error">Your menu loaded, but your cart could not. {cartLoadError}</p>
          <button className="secondary-button" onClick={retryCart} type="button">
            Retry cart
          </button>
        </div>
      )}
      {cartError && (
        <p className="form-error" role="alert">
          {cartError}
        </p>
      )}
    </main>
  );
}

function AddToCartButton({
  restaurantId,
  item,
  cart,
  cartLoading,
  cartLoadError,
  setCart,
  onError,
}) {
  const busyRef = useRef(false);
  const [busy, setBusy] = useState(false);
  const quantity =
    cart?.restaurant.id === restaurantId
      ? cart.items.find((entry) => entry.menuItemId === item.id)?.quantity || 0
      : 0;
  async function changeQuantity(nextQuantity) {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    onError('');
    try {
      const response =
        nextQuantity === 0
          ? await removeCartItem(item.id)
          : quantity === 0
            ? await addCartItem(restaurantId, item.id)
            : await updateCartItem(item.id, nextQuantity);
      setCart(response.cart);
    } catch (error) {
      onError(error.message);
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }
  return quantity === 0 ? (
    <button
      className="secondary-button"
      disabled={busy || cartLoading || Boolean(cartLoadError)}
      onClick={() => changeQuantity(1)}
      type="button"
    >
      {busy ? 'Adding...' : 'Add to cart'}
    </button>
  ) : (
    <div
      className="quantity-control"
      role="group"
      aria-label={`${item.name} quantity, ${quantity}`}
    >
      <button
        aria-label={`Decrease ${item.name} quantity`}
        disabled={busy}
        onClick={() => changeQuantity(quantity - 1)}
        type="button"
      >
        −
      </button>
      <span aria-live="polite">{quantity}</span>
      <button
        aria-label={`Increase ${item.name} quantity`}
        disabled={busy || quantity >= (cart?.configuration?.maxItemQuantity ?? 99)}
        onClick={() => changeQuantity(quantity + 1)}
        type="button"
      >
        +
      </button>
    </div>
  );
}
