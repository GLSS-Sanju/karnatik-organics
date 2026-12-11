import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { apiFetch } from '../api/client';
import { SEOHead } from '../components/SEOHead';

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [responseMsg, setResponseMsg] = useState('');
  const [smtpConfigured, setSmtpConfigured] = useState<boolean | null>(null);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const res = await apiFetch<{ message: string; smtp_configured: boolean }>(
        '/api/v1/auth/forgot-password',
        {
          method: 'POST',
          body: JSON.stringify({ email: email.trim() }),
        }
      );
      setResponseMsg(res.message);
      setSmtpConfigured(res.smtp_configured);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to process request.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <SEOHead
        title="Forgot Password"
        description="Request a secure time-limited password reset link for your Karnatik Organics account."
        canonicalPath="/forgot-password"
        noIndex
      />

      <div className="mx-auto max-w-md px-4 py-14 sm:px-6">
        <div className="card-surface p-6 sm:p-8">
          <h1 className="text-3xl font-bold">Reset Password</h1>
          <p className="mt-2 text-sm text-[var(--text-muted)]">
            Enter your email address to initiate a single-use, 15-minute password reset link.
          </p>

          {error && (
            <div role="alert" className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-900">
              {error}
            </div>
          )}

          {responseMsg ? (
            <div className="mt-5 space-y-3 rounded-xl border border-emerald-300 bg-emerald-50 p-4 text-sm text-emerald-950 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-200">
              <p>{responseMsg}</p>
              {smtpConfigured === false && (
                <p className="text-xs opacity-85">
                  Note: Outbound SMTP email delivery is not currently configured on this local
                  server. Configure SMTP settings in <code>backend/.env</code> to deliver automated
                  reset links by email.
                </p>
              )}
              <Link to="/login" className="btn-secondary mt-2 inline-flex">
                Back to Login
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              <div>
                <label htmlFor="fp-email" className="block text-xs font-semibold">
                  Email Address
                </label>
                <input
                  id="fp-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="input-field mt-1"
                />
              </div>
              <button type="submit" disabled={submitting} className="btn-primary w-full">
                {submitting ? 'Processing...' : 'Request Reset Link'}
              </button>
            </form>
          )}
        </div>
      </div>
    </>
  );
}
