import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { CheckCircle2, Eye, EyeOff } from 'lucide-react';
import { apiFetch } from '../api/client';
import { SEOHead } from '../components/SEOHead';
import { useCustomerAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { useToast } from '../context/ToastContext';
import type { CustomerUser } from '../types';

function safeRedirectTarget(raw: string | null): string {
  if (!raw || !raw.startsWith('/') || raw.startsWith('//')) return '/account';
  return raw;
}

export function RegisterPage() {
  const { setCustomer } = useCustomerAuth();
  const { syncGuestCartOnLogin } = useCart();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [params] = useSearchParams();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [mobile, setMobile] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [termsAccepted, setTermsAccepted] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const pwRules = [
    { label: 'At least 10 characters', ok: password.length >= 10 },
    { label: 'Uppercase & lowercase letters', ok: /[A-Z]/.test(password) && /[a-z]/.test(password) },
    { label: 'At least one number', ok: /\d/.test(password) },
    { label: 'At least one special character', ok: /[^A-Za-z0-9]/.test(password) },
  ];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    if (!termsAccepted) {
      setError('Please accept the Terms and Conditions.');
      return;
    }

    setSubmitting(true);
    try {
      const user = await apiFetch<CustomerUser>('/api/v1/auth/register', {
        method: 'POST',
        body: JSON.stringify({
          full_name: fullName.trim(),
          email: email.trim(),
          mobile_number: mobile.trim(),
          password,
          confirm_password: confirmPassword,
          terms_accepted: termsAccepted,
        }),
      });
      setCustomer(user);
      await syncGuestCartOnLogin();
      showToast('Account created. Welcome to Karnatik Organics!', 'success');
      navigate(safeRedirectTarget(params.get('next')));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Registration failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <SEOHead
        title="Customer Registration"
        description="Create your Karnatik Organics customer account to place orders and track handmade soap deliveries."
        canonicalPath="/register"
        noIndex
      />

      <div className="mx-auto max-w-lg px-4 py-12 sm:px-6">
        <div className="card-surface p-6 sm:p-8">
          <h1 className="text-3xl font-bold">Create Customer Account</h1>
          <p className="mt-2 text-sm text-[var(--text-muted)]">
            Register securely to manage delivery addresses, place orders, and track shipments.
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
              <label htmlFor="reg-name" className="block text-xs font-semibold">
                Full Name
              </label>
              <input
                id="reg-name"
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="input-field mt-1"
              />
            </div>

            <div>
              <label htmlFor="reg-email" className="block text-xs font-semibold">
                Email Address
              </label>
              <input
                id="reg-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input-field mt-1"
              />
            </div>

            <div>
              <label htmlFor="reg-mobile" className="block text-xs font-semibold">
                Mobile Number (10-digit Indian mobile)
              </label>
              <input
                id="reg-mobile"
                type="tel"
                required
                placeholder="9876543210"
                value={mobile}
                onChange={(e) => setMobile(e.target.value)}
                className="input-field mt-1"
              />
            </div>

            <div>
              <label htmlFor="reg-password" className="block text-xs font-semibold">
                Password
              </label>
              <div className="relative mt-1">
                <input
                  id="reg-password"
                  type={showPassword ? 'text' : 'password'}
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
              <ul className="mt-2 grid grid-cols-1 gap-1 text-xs sm:grid-cols-2">
                {pwRules.map((rule) => (
                  <li
                    key={rule.label}
                    className={`flex items-center gap-1.5 ${
                      rule.ok ? 'text-emerald-700 dark:text-emerald-400' : 'text-[var(--text-muted)]'
                    }`}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                    <span>{rule.label}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <label htmlFor="reg-confirm" className="block text-xs font-semibold">
                Confirm Password
              </label>
              <input
                id="reg-confirm"
                type={showPassword ? 'text' : 'password'}
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="input-field mt-1"
              />
            </div>

            <label className="flex items-start gap-2.5 text-xs text-[var(--text-muted)]">
              <input
                type="checkbox"
                checked={termsAccepted}
                onChange={(e) => setTermsAccepted(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded"
              />
              <span>
                I accept the{' '}
                <Link to="/terms" className="font-semibold text-[var(--brand-primary)] underline">
                  Terms &amp; Conditions
                </Link>{' '}
                and{' '}
                <Link to="/privacy" className="font-semibold text-[var(--brand-primary)] underline">
                  Privacy Policy
                </Link>
                .
              </span>
            </label>

            <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
              {submitting ? 'Creating Account...' : 'Create Account'}
            </button>
          </form>

          <p className="mt-5 text-center text-sm text-[var(--text-muted)]">
            Already registered?{' '}
            <Link to="/login" className="font-semibold text-[var(--brand-primary)] hover:underline">
              Sign In
            </Link>
          </p>
        </div>
      </div>
    </>
  );
}
