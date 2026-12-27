import { createContext, useContext } from 'react';

export const AuthContext = createContext(null);
export const CityContext = createContext(null);

export function useCity() {
  return useContext(CityContext);
}

export function useAuth() {
  return useContext(AuthContext);
}
