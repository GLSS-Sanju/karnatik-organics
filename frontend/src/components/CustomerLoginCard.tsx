import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Eye, EyeOff } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useCustomerAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { useToast } from '../context/ToastContext';
import type { AdminUser, CustomerUser } from '../types';

type LoginResponse =
  | {
      account_type: 'admin';
      redirect_to?: string;
      admin: AdminUser;
    }
  | (CustomerUser & {
      account_type?: 'customer';
      redirect_to?: string;
    });

interface CustomerLoginCardProps {
  redirectTo?: string | null;
}

export function CustomerLoginCard({ redirectTo }: CustomerLoginCardProps) {
  const { setCustomer } = useCustomerAuth();
  const { setAdmin } = useAdminAuth();
  const { syncGuestCartOnLogin } = useCart();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [totpCode, setTotpCode] = useState('');
  const [needsTotp, setNeedsTotp] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const res = await apiFetch<LoginResponse>('/api/v1/auth/login', {
        method: 'POST',
        body: JSON.stringify({
          email: email.trim(),
          password,
          remember_me: rememberMe,
          totp_code: totpCode.trim() || null,
        }),
      });
      if (res.account_type === 'admin' && 'admin' in res) {
        setCustomer(null);
        setAdmin(res.admin);
        showToast(`Welcome back, ${res.admin.display_name}.`, 'success');
        navigate(res.redirect_to || '/admin/dashboard');
        return;
      }
      const user = res as CustomerUser;
      setAdmin(null);
      setCustomer(user);
      await syncGuestCartOnLogin();
      showToast(`Welcome back, ${user.full_name}.`, 'success');
      if (redirectTo) {
        navigate(redirectTo);
      }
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
    <div className="card-surface p-6 sm:p-8">
      <h1 className="text-3xl font-bold">Login</h1>
      <p className="mt-2 text-sm text-[var(--text-muted)]">
        Sign in with your email address or username and password.
      </p>

      {error && (
        <div
          role="alert"
          className="mt-4 rounded-xl border border-red-300 bg-red-50 p-3 text-sm text-red-900 dark:border-red-900 dark:bg-red-950 dark:text-red-200"
        >
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        <div>
          <label htmlFor="login-email" className="block text-xs font-semibold">
            Email address or username <span className="text-red-600">*</span>
          </label>
          <input
            id="login-email"
            type="text"
            autoComplete="username"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="input-field mt-1"
          />
        </div>

        <div>
          <label htmlFor="login-password" className="block text-xs font-semibold">
            Password <span className="text-red-600">*</span>
          </label>
          <div className="relative mt-1">
            <input
              id="login-password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="input-field pr-10"
            />
            <button
              type="button"
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              onClick={() => setShowPassword((s) => !s)}
              className="absolute right-3 top-2.5 text-[var(--text-muted)]"
            >
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {needsTotp && (
          <div>
            <label htmlFor="login-totp" className="block text-xs font-semibold">
              6-Digit Verification Code <span className="text-red-600">*</span>
            </label>
            <input
              id="login-totp"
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

        <div className="flex items-center justify-between text-xs">
          <label className="flex items-center gap-2 text-[var(--text-muted)]">
            <input
              type="checkbox"
              checked={rememberMe}
              onChange={(e) => setRememberMe(e.target.checked)}
              className="h-4 w-4 rounded"
            />
            <span>Remember me (14 days)</span>
          </label>

          <Link
            to="/forgot-password"
            className="font-semibold text-[var(--brand-primary)] hover:underline"
          >
            Lost your password?
          </Link>
        </div>

        <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
          {submitting ? 'Logging in...' : 'Log in'}
        </button>
      </form>

      <p className="mt-5 text-center text-sm text-[var(--text-muted)]">
        New to Karnatik Organics?{' '}
        <Link to="/register" className="font-semibold text-[var(--brand-primary)] hover:underline">
          Create an Account
        </Link>
      </p>
    </div>
  );
}
