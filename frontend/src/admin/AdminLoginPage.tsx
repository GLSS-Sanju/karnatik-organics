import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Eye, EyeOff } from 'lucide-react';
import { apiFetch } from '../api/client';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import type { AdminUser } from '../types';

export function AdminLoginPage() {
  const { admin, setAdmin } = useAdminAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [totpCode, setTotpCode] = useState('');
  const [needsTotp, setNeedsTotp] = useState(false);
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (admin) navigate('/admin/dashboard');
  }, [admin, navigate]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const me = await apiFetch<AdminUser>('/api/v1/admin/auth/login', {
        method: 'POST',
        body: JSON.stringify({
          email: email.trim(),
          password,
          totp_code: totpCode.trim() || null,
        }),
      });
      setAdmin(me);
      navigate('/admin/dashboard');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Login failed.';
      if (msg.toLowerCase().includes('totp')) {
        setNeedsTotp(true);
      }
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <SEOHead
        title="Administrator Login"
        description="Restricted administrative portal for Karnatik Organics."
        canonicalPath="/admin/login"
        noIndex
      />
      <div className="flex min-h-screen items-center justify-center bg-[var(--bg-primary)] px-4">
        <div className="card-surface w-full max-w-md p-6 sm:p-8">
          <div className="flex items-center gap-3 text-[var(--brand-primary)]">
            <picture className="h-11 w-11 shrink-0">
              <source srcSet="/images/brand/logo.webp" type="image/webp" />
              <img
                src="/images/brand/logo.png"
                alt="Karnatik Organics logo"
                width={44}
                height={44}
                className="h-11 w-11 rounded-full object-contain shadow-sm ring-1 ring-[var(--border-subtle)]"
              />
            </picture>
            <h1 className="text-2xl font-bold text-[var(--text-primary)]">
              Administrator Console
            </h1>
          </div>
          <p className="mt-2 text-xs text-[var(--text-muted)]">
            Authorized business owners and staff only. All access attempts are audit-logged.
          </p>

          {error && (
            <div role="alert" className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-900">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label htmlFor="adm-email" className="block text-xs font-semibold">
                Administrator Username or Email
              </label>
              <input
                id="adm-email"
                type="text"
                autoComplete="username"
                placeholder="admin or owner@karnatikorganics.in"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input-field mt-1"
              />
            </div>

            <div>
              <label htmlFor="adm-password" className="block text-xs font-semibold">
                Password
              </label>
              <div className="relative mt-1">
                <input
                  id="adm-password"
                  type={showPw ? 'text' : 'password'}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="input-field pr-10"
                />
                <button
                  type="button"
                  aria-label="Toggle password visibility"
                  onClick={() => setShowPw((s) => !s)}
                  className="absolute right-3 top-2.5 text-[var(--text-muted)]"
                >
                  {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {needsTotp && (
              <div>
                <label htmlFor="adm-totp" className="block text-xs font-semibold">
                  Authenticator 6-Digit Code
                </label>
                <input
                  id="adm-totp"
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  required
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value)}
                  className="input-field mt-1"
                />
              </div>
            )}

            <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
              {submitting ? 'Authenticating...' : 'Sign In to Console'}
            </button>
          </form>

          <div className="mt-6 text-center text-xs text-[var(--text-muted)]">
            <Link to="/" className="hover:underline">
              ← Return to Public Storefront
            </Link>
          </div>
        </div>
      </div>
    </>
  );
}
