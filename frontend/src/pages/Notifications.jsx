import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { getNotifications, markAllNotificationsRead, markNotificationRead } from '../api.js';

export function Notifications({ user }) {
  const [open, setOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [updating, setUpdating] = useState(false);
  const requestId = useRef(0);
  const toggleRef = useRef(null);

  const load = useCallback(async () => {
    const id = ++requestId.current;
    try {
      const response = await getNotifications();
      if (id !== requestId.current) return;
      setNotifications(response.notifications || []);
      setUnreadCount(response.unreadCount || 0);
      setError('');
    } catch {
      if (id === requestId.current) {
        setError('We couldn’t load your notifications. Please try again.');
      }
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const initial = window.setTimeout(load, 0);
    const interval = window.setInterval(load, 15000);
    return () => {
      window.clearTimeout(initial);
      window.clearInterval(interval);
      requestId.current += 1;
    };
  }, [load]);

  async function mark(notification) {
    if (notification?.read) return;
    setUpdating(true);
    try {
      if (notification) await markNotificationRead(notification.id);
      else await markAllNotificationsRead();
      await load();
    } catch {
      setError('We couldn’t update your notifications. Please try again.');
    } finally {
      setUpdating(false);
    }
  }

  return (
    <div
      className="notifications"
      onKeyDown={(event) => {
        if (event.key === 'Escape' && open) {
          setOpen(false);
          toggleRef.current?.focus();
        }
      }}
    >
      {open && (
        <section
          className="notifications-panel"
          id="notifications-panel"
          aria-label="Notifications"
        >
          <div className="notifications-heading">
            <h2>Notifications</h2>
            <button
              className="secondary-button"
              type="button"
              onClick={() => {
                setOpen(false);
                toggleRef.current?.focus();
              }}
            >
              Close
            </button>
          </div>
          {error && (
            <div role="alert">
              <p className="form-error">{error}</p>
              <button className="secondary-button" type="button" onClick={load}>
                Try again
              </button>
            </div>
          )}
          {unreadCount > 0 && (
            <button
              className="secondary-button"
              type="button"
              disabled={updating}
              onClick={() => mark(null)}
            >
              Mark all as read
            </button>
          )}
          {loading ? (
            <p role="status">Loading notifications...</p>
          ) : notifications.length === 0 ? (
            !error && <p>No notifications yet.</p>
          ) : (
            <ul className="notifications-list">
              {notifications.map((notification) => (
                <li
                  key={notification.id}
                  className={notification.read ? '' : 'notification-unread'}
                >
                  <p>{notification.message}</p>
                  <small>{new Date(notification.createdAt).toLocaleString()}</small>
                  <div className="inline-actions">
                    {user.role === 'CUSTOMER' && notification.orderId && (
                      <Link
                        to={`/orders/${notification.orderId}`}
                        onClick={() => {
                          setOpen(false);
                          mark(notification);
                        }}
                      >
                        View order
                      </Link>
                    )}
                    {!notification.read && (
                      <button
                        className="secondary-button"
                        type="button"
                        disabled={updating}
                        onClick={() => mark(notification)}
                      >
                        Mark as read
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
      <button
        ref={toggleRef}
        className="primary-button notifications-toggle"
        type="button"
        aria-expanded={open}
        aria-controls={open ? 'notifications-panel' : undefined}
        onClick={() => {
          if (!open) load();
          setOpen(!open);
        }}
      >
        Notifications{unreadCount > 0 ? ` (${unreadCount})` : ''}
      </button>
    </div>
  );
}
