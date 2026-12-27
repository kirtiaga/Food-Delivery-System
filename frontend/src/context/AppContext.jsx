import { useCallback, useEffect, useState } from 'react';
import {
  ApiError,
  SESSION_EXPIRED_EVENT,
  getCurrentUser,
  login,
  logout,
  register,
} from '../api.js';
import { AuthContext, CityContext } from './appContexts.js';

export function CityProvider({ children }) {
  const [selectedCity, setSelectedCity] = useState(
    () => sessionStorage.getItem('customer-city') || '',
  );
  const [isChangingCity, setIsChangingCity] = useState(false);
  const chooseCity = useCallback((city) => {
    const normalizedCity = city.trim();
    setSelectedCity(normalizedCity);
    setIsChangingCity(false);
    if (normalizedCity) sessionStorage.setItem('customer-city', normalizedCity);
    else sessionStorage.removeItem('customer-city');
  }, []);
  const startChangingCity = useCallback(() => setIsChangingCity(true), []);
  const cancelChangingCity = useCallback(() => setIsChangingCity(false), []);
  return (
    <CityContext.Provider
      value={{ selectedCity, chooseCity, isChangingCity, startChangingCity, cancelChangingCity }}
    >
      {children}
    </CityContext.Provider>
  );
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionError, setSessionError] = useState('');

  useEffect(() => {
    let active = true;
    getCurrentUser()
      .then((currentUser) => {
        if (active) {
          setUser(currentUser);
        }
      })
      .catch((error) => {
        if (active) {
          setUser(null);
          if (error instanceof ApiError && (error.status === 422 || error.status === 401)) {
            setSessionError('');
            return;
          }
          setSessionError(
            `We could not restore your previous session. ${
              error instanceof ApiError ? error.message : 'Please sign in again.'
            }`,
          );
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

  useEffect(() => {
    function expireSession() {
      setUser(null);
      setSessionError('Your session has expired. Please sign in again.');
    }
    window.addEventListener(SESSION_EXPIRED_EVENT, expireSession);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, expireSession);
  }, []);

  async function signIn(credentials) {
    const response = await login(credentials);
    setSessionError('');
    setUser(response.user);
  }

  async function signUp(details) {
    const response = await register(details);
    setSessionError('');
    if (response.user) {
      setUser(response.user);
    }
    return response;
  }

  async function signOut() {
    await logout();
    setSessionError('');
    setUser(null);
  }

  const reloadUser = useCallback(async () => {
    try {
      const currentUser = await getCurrentUser();
      if (currentUser) {
        setUser((previous) =>
          previous && previous.id === currentUser.id ? currentUser : previous,
        );
      }
    } catch {
      // The rider can refresh the verification status and try again.
    }
  }, []);

  function clearSession() {
    setUser(null);
    setSessionError('');
  }

  return (
    <AuthContext.Provider
      value={{ user, loading, sessionError, signIn, signUp, signOut, clearSession, reloadUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}
