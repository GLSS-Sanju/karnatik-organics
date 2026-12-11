import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiFetch } from '../api/client';
import type { AdminUser } from '../types';

interface AdminAuthContextValue {
  admin: AdminUser | null;
  loading: boolean;
  refreshAdmin: () => Promise<AdminUser | null>;
  setAdmin: React.Dispatch<React.SetStateAction<AdminUser | null>>;
  logoutAdmin: () => Promise<void>;
  hasPermission: (code: string) => boolean;
}

const AdminAuthContext = createContext<AdminAuthContextValue | undefined>(undefined);

export function AdminAuthProvider({ children }: { children: React.ReactNode }) {
  const [admin, setAdmin] = useState<AdminUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshAdmin = useCallback(async () => {
    try {
      const res = await apiFetch<{ authenticated: boolean; admin: AdminUser | null }>(
        '/api/v1/admin/auth/session'
      );
      setAdmin(res.authenticated ? res.admin : null);
      return res.authenticated ? res.admin : null;
    } catch {
      setAdmin(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (typeof window !== 'undefined' && window.location.pathname.startsWith('/admin')) {
      void refreshAdmin();
    } else {
      setLoading(false);
    }
  }, [refreshAdmin]);

  const logoutAdmin = useCallback(async () => {
    try {
      await apiFetch('/api/v1/admin/auth/logout', { method: 'POST' });
    } finally {
      setAdmin(null);
    }
  }, []);

  const hasPermission = useCallback(
    (code: string) => Boolean(admin?.permissions.includes(code)),
    [admin]
  );

  return (
    <AdminAuthContext.Provider
      value={{ admin, loading, refreshAdmin, setAdmin, logoutAdmin, hasPermission }}
    >
      {children}
    </AdminAuthContext.Provider>
  );
}

export function useAdminAuth(): AdminAuthContextValue {
  const ctx = useContext(AdminAuthContext);
  if (!ctx) throw new Error('useAdminAuth must be used within AdminAuthProvider');
  return ctx;
}
