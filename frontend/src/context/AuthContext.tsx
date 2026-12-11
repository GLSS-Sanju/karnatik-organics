import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiFetch } from '../api/client';
import type { CustomerUser } from '../types';

interface AuthContextValue {
  customer: CustomerUser | null;
  loading: boolean;
  refreshCustomer: () => Promise<CustomerUser | null>;
  setCustomer: React.Dispatch<React.SetStateAction<CustomerUser | null>>;
  logoutCustomer: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [customer, setCustomer] = useState<CustomerUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshCustomer = useCallback(async () => {
    try {
      const res = await apiFetch<{ authenticated: boolean; user: CustomerUser | null }>(
        '/api/v1/auth/session'
      );
      setCustomer(res.authenticated ? res.user : null);
      return res.authenticated ? res.user : null;
    } catch {
      setCustomer(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshCustomer();
  }, [refreshCustomer]);

  const logoutCustomer = useCallback(async () => {
    try {
      await apiFetch('/api/v1/auth/logout', { method: 'POST' });
    } finally {
      setCustomer(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{ customer, loading, refreshCustomer, setCustomer, logoutCustomer }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useCustomerAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useCustomerAuth must be used within AuthProvider');
  return ctx;
}
