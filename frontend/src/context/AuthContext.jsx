import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { authApi, getApiError } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem('krikbuzz_token'));
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('krikbuzz_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(Boolean(localStorage.getItem('krikbuzz_token')));
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authModalMode, setAuthModalMode] = useState('login');

  useEffect(() => {
    let active = true;
    if (!token) {
      setLoading(false);
      return;
    }
    authApi
      .me()
      .then((me) => {
        if (!active) return;
        setUser(me);
        localStorage.setItem('krikbuzz_user', JSON.stringify(me));
      })
      .catch(() => {
        if (!active) return;
        localStorage.removeItem('krikbuzz_token');
        localStorage.removeItem('krikbuzz_user');
        setToken(null);
        setUser(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [token]);

  const persistSession = (data) => {
    localStorage.setItem('krikbuzz_token', data.token);
    localStorage.setItem('krikbuzz_user', JSON.stringify(data.user));
    setToken(data.token);
    setUser(data.user);
    setAuthModalOpen(false);
  };

  const login = useCallback(async (email, password) => {
    try {
      const data = await authApi.login({ email, password });
      persistSession(data);
      return { ok: true, user: data.user };
    } catch (err) {
      return { ok: false, error: getApiError(err, 'Login failed.') };
    }
  }, []);

  const signup = useCallback(async (name, email, password) => {
    try {
      const data = await authApi.signup({ name, email, password });
      persistSession(data);
      return { ok: true, user: data.user };
    } catch (err) {
      return { ok: false, error: getApiError(err, 'Signup failed.') };
    }
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem('krikbuzz_token');
    localStorage.removeItem('krikbuzz_user');
    setToken(null);
    setUser(null);
  }, []);

  const openAuthModal = useCallback((mode = 'login') => {
    setAuthModalMode(mode);
    setAuthModalOpen(true);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        loading,
        isAuthenticated: Boolean(user && token),
        isAdmin: user?.role === 'admin',
        login,
        signup,
        logout,
        authModalOpen,
        authModalMode,
        setAuthModalMode,
        setAuthModalOpen,
        openAuthModal,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
