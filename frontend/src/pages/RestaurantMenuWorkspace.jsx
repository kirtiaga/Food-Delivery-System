import { useCallback, useEffect, useRef, useState } from 'react';
import { ConfirmAction } from './ConfirmAction.jsx';
import {
  deleteRestaurantMenuItem,
  updateRestaurantMenuItem,
  getRestaurantMenus,
  createRestaurantMenuItem,
  updateRestaurantMenuItemPrice,
} from '../api.js';
import { LoadingState } from './SharedLayout.jsx';
import './order-menu-ui.css';

export function RestaurantMenuWorkspace() {
  const [restaurants, setRestaurants] = useState([]);
  const [restaurantId, setRestaurantId] = useState('');
  const [prices, setPrices] = useState({});
  const savedPrices = useRef({});
  const [editingItem, setEditingItem] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [saving, setSaving] = useState(false);

  const loadMenus = useCallback(async (savedItemId = null) => {
    setError('');
    try {
      const response = await getRestaurantMenus();
      setRestaurants(response.restaurants);
      const previous = savedPrices.current;
      const items = response.restaurants.flatMap((restaurant) => restaurant.items);
      setPrices((current) =>
        Object.fromEntries(
          items.map((item) => {
            const hasDraft =
              item.id !== savedItemId &&
              current[item.id] !== undefined &&
              previous[item.id] !== undefined &&
              String(current[item.id]) !== String(previous[item.id]);
            return [item.id, hasDraft ? current[item.id] : item.price];
          }),
        ),
      );
      savedPrices.current = Object.fromEntries(items.map((item) => [item.id, item.price]));
      setRestaurantId((current) => current || String(response.restaurants[0]?.id || ''));
    } catch {
      setError('We couldn’t load your menu. Please try again.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const initialLoad = window.setTimeout(loadMenus, 0);
    return () => window.clearTimeout(initialLoad);
  }, [loadMenus]);

  async function addMenuItem(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const formData = new FormData(form);
    setSaving(true);
    setError('');
    setNotice('');
    try {
      await createRestaurantMenuItem(Number(restaurantId), {
        name: String(formData.get('name')).trim(),
        description: String(formData.get('description')).trim(),
        price: String(formData.get('price')),
      });
      form.reset();
      setNotice('Menu item added.');
      await loadMenus();
    } catch (saveError) {
      setError(
        saveError instanceof Error ? saveError.message : 'The menu item could not be added.',
      );
    } finally {
      setSaving(false);
    }
  }

  async function savePrice(menuItemId) {
    setSaving(true);
    setError('');
    setNotice('');
    try {
      await updateRestaurantMenuItemPrice(menuItemId, prices[menuItemId]);
      setNotice('Menu price updated.');
      await loadMenus(menuItemId);
    } catch (saveError) {
      setError(
        saveError instanceof Error ? saveError.message : 'The menu price could not be updated.',
      );
    } finally {
      setSaving(false);
    }
  }

  async function changeMenuItem(action, successMessage, closeEditorFor = null) {
    setSaving(true);
    setError('');
    setNotice('');
    try {
      await action();
      setNotice(successMessage);
      if (closeEditorFor !== null) {
        setEditingItem((current) => (current?.id === closeEditorFor ? null : current));
      }
      await loadMenus();
    } catch (saveError) {
      setError(
        saveError instanceof Error ? saveError.message : 'We couldn’t update this menu item.',
      );
    } finally {
      setSaving(false);
    }
  }

  function saveItemDetails(event) {
    event.preventDefault();
    changeMenuItem(
      () =>
        updateRestaurantMenuItem(editingItem.id, {
          name: editingItem.name.trim(),
          description: editingItem.description.trim(),
        }),
      'Menu item updated.',
      editingItem.id,
    );
  }

  return (
    <section aria-labelledby="restaurant-menu-title" className="restaurant-menu-workspace">
      <div className="restaurant-menu-heading">
        <div>
          <p className="eyebrow">Manage your menu</p>
          <h2 id="restaurant-menu-title">Menu items and prices</h2>
        </div>
        <button className="secondary-button" disabled={loading} onClick={loadMenus} type="button">
          Refresh menu
        </button>
      </div>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="restaurant-menu-notice" role="status">
          {notice}
        </p>
      )}
      {loading ? (
        <LoadingState message="Loading menu..." />
      ) : (
        <>
          <form className="restaurant-menu-add-form" onSubmit={addMenuItem}>
            <h3>Add a menu item</h3>
            <label>
              Restaurant
              <select
                onChange={(event) => setRestaurantId(event.target.value)}
                required
                value={restaurantId}
              >
                {restaurants.map((restaurant) => (
                  <option key={restaurant.id} value={restaurant.id}>
                    {restaurant.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Item name
              <input maxLength="150" name="name" required />
            </label>
            <label>
              Description
              <input maxLength="500" name="description" />
            </label>
            <label>
              Price (₹)
              <input max="99999999.99" min="0" name="price" required step="0.01" type="number" />
            </label>
            <button className="primary-button" disabled={saving || !restaurantId} type="submit">
              {saving ? 'Saving…' : 'Add item'}
            </button>
          </form>
          {restaurants.map((restaurant) => (
            <article className="restaurant-menu-card" key={restaurant.id}>
              <div className="restaurant-menu-card-heading">
                <h3>{restaurant.name}</h3>
                <span className="restaurant-menu-count">
                  {restaurant.items.length} {restaurant.items.length === 1 ? 'item' : 'items'}
                </span>
              </div>
              {restaurant.items.length === 0 ? (
                <p className="restaurant-menu-empty">No items yet. Add the first item above.</p>
              ) : (
                <ul className="restaurant-managed-menu">
                  {restaurant.items.map((item) => (
                    <li key={item.id}>
                      <div className="restaurant-managed-menu-details">
                        <strong>{item.name}</strong>
                        {item.description && <span>{item.description}</span>}
                        {item.available === false && (
                          <span className="unavailable-label">Currently unavailable</span>
                        )}
                        {editingItem?.id === item.id && (
                          <form className="menu-item-edit-form" onSubmit={saveItemDetails}>
                            <label>
                              Item name
                              <input
                                maxLength="150"
                                required
                                value={editingItem.name}
                                onChange={(event) =>
                                  setEditingItem({ ...editingItem, name: event.target.value })
                                }
                              />
                            </label>
                            <label>
                              Description
                              <input
                                maxLength="500"
                                value={editingItem.description}
                                onChange={(event) =>
                                  setEditingItem({
                                    ...editingItem,
                                    description: event.target.value,
                                  })
                                }
                              />
                            </label>
                            <div className="inline-actions">
                              <button className="primary-button" disabled={saving} type="submit">
                                Save details
                              </button>
                              <button
                                className="secondary-button"
                                disabled={saving}
                                onClick={() => setEditingItem(null)}
                                type="button"
                              >
                                Cancel editing
                              </button>
                            </div>
                          </form>
                        )}
                        <div className="inline-actions menu-item-actions">
                          <button
                            className="secondary-button"
                            disabled={saving}
                            aria-label={`${item.available === false ? 'Mark available' : 'Mark sold out'}: ${item.name}`}
                            onClick={() =>
                              changeMenuItem(
                                () =>
                                  updateRestaurantMenuItem(item.id, {
                                    available: item.available === false,
                                  }),
                                item.available === false
                                  ? 'Menu item marked available.'
                                  : 'Menu item marked sold out.',
                              )
                            }
                            type="button"
                          >
                            {item.available === false ? 'Mark available' : 'Mark sold out'}
                          </button>
                          <button
                            className="secondary-button"
                            disabled={saving}
                            aria-label={`Edit details: ${item.name}`}
                            onClick={() =>
                              setEditingItem({
                                id: item.id,
                                name: item.name,
                                description: item.description || '',
                              })
                            }
                            type="button"
                          >
                            Edit details
                          </button>
                          <ConfirmAction
                            className="secondary-button reject-button"
                            disabled={saving}
                            ariaLabel={`Remove: ${item.name}`}
                            message={`Remove ${item.name} from the menu?`}
                            confirmLabel="Remove item"
                            onConfirm={() =>
                              changeMenuItem(
                                () => deleteRestaurantMenuItem(item.id),
                                'Menu item removed.',
                                item.id,
                              )
                            }
                          >
                            Remove
                          </ConfirmAction>
                        </div>
                      </div>
                      <div className="restaurant-menu-price-panel">
                        <div className="restaurant-menu-price-heading">
                          <label htmlFor={`menu-price-${item.id}`}>Price</label>
                          {String(prices[item.id] ?? item.price) !== String(item.price) && (
                            <span className="restaurant-menu-price-changed">Unsaved changes</span>
                          )}
                        </div>
                        <div className="restaurant-menu-price-controls">
                          <div className="restaurant-menu-price-input">
                            <span aria-hidden="true">₹</span>
                            <input
                              id={`menu-price-${item.id}`}
                              max="99999999.99"
                              min="0"
                              onChange={(event) =>
                                setPrices((current) => ({
                                  ...current,
                                  [item.id]: event.target.value,
                                }))
                              }
                              step="0.01"
                              type="number"
                              value={prices[item.id] ?? item.price}
                            />
                          </div>
                          <button
                            aria-label={`Save price: ${item.name}`}
                            className="primary-button save-menu-price-button"
                            disabled={
                              saving || String(prices[item.id] ?? item.price) === item.price
                            }
                            onClick={() => savePrice(item.id)}
                            type="button"
                          >
                            Save price
                          </button>
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </article>
          ))}
        </>
      )}
    </section>
  );
}
