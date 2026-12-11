import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { apiFetch } from '../api/client';
import { SEOHead } from '../components/SEOHead';

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const initialToken = params.get('token') || '';

  const [token, setToken] = useState(initialToken);
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (newPassword !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    setSubmitting(true);
    try {
      await apiFetch('/api/v1/auth/reset-password', {
        method: 'POST',
        body: JSON.stringify({
          token: token.trim(),
          new_password: newPassword,
          confirm_password: confirmPassword,
        }),
      });
      setDone(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reset password.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <SEOHead
        title="Set New Password"
        description="Complete your password reset for Karnatik Organics."
        canonicalPath="/reset-password"
        noIndex
      />

      <div className="mx-auto max-w-md px-4 py-14 sm:px-6">
        <div className="card-surface p-6 sm:p-8">
          <h1 className="text-3xl font-bold">Set New Password</h1>

          {error && (
            <div role="alert" className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-900">
              {error}
            </div>
          )}

          {done ? (
            <div className="mt-5 space-y-4">
              <p className="rounded-xl bg-emerald-50 p-4 text-sm text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200">
                Your password has been updated. All previous sessions have been logged out for
                security.
              </p>
              <Link to="/login" className="btn-primary w-full">
                Sign In Now
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              {!initialToken && (
                <div>
                  <label htmlFor="rp-token" className="block text-xs font-semibold">
                    Reset Token
                  </label>
                  <input
                    id="rp-token"
                    type="text"
                    required
                    value={token}
                    onChange={(e) => setToken(e.target.value)}
                    className="input-field mt-1"
                  />
                </div>
              )}

              <div>
                <label htmlFor="rp-new" className="block text-xs font-semibold">
                  New Password (min 10 chars, upper, lower, digit, special)
                </label>
                <input
                  id="rp-new"
                  type="password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="input-field mt-1"
                />
              </div>

              <div>
                <label htmlFor="rp-confirm" className="block text-xs font-semibold">
                  Confirm New Password
                </label>
                <input
                  id="rp-confirm"
                  type="password"
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="input-field mt-1"
                />
              </div>

              <button type="submit" disabled={submitting} className="btn-primary w-full">
                {submitting ? 'Updating...' : 'Update Password'}
              </button>
            </form>
          )}
        </div>
      </div>
    </>
  );
}
