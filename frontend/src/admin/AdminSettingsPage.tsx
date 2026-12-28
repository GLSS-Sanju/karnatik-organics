import React, { useEffect, useState } from 'react';
import { ShieldCheck } from 'lucide-react';
import { apiFetch } from '../api/client';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useStoreInfo } from '../context/StoreContext';
import { useToast } from '../context/ToastContext';
import type { AuditLogEntry, ContactMessageItem, PublicStoreInfo } from '../types';
import { AdminAccessManager } from './AdminAccessManager';
import { AdminLayout } from './AdminLayout';
import { BrandingThemeCard } from './BrandingThemeCard';
import { DatabaseBackupsCard } from './DatabaseBackupsCard';
import { GstSettingsCard } from './GstSettingsCard';
import { HomepageSectionsCard } from './HomepageSectionsCard';
import { OurStorySettingsCard } from './OurStorySettingsCard';

export function AdminSettingsPage() {
  const { admin, refreshAdmin, hasPermission } = useAdminAuth();
  const { refreshStoreInfo } = useStoreInfo();
  const { showToast } = useToast();

  const [form, setForm] = useState<PublicStoreInfo | null>(null);
  const [saving, setSaving] = useState(false);

  // TOTP MFA state
  const [totpSetup, setTotpSetup] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [totpCode, setTotpCode] = useState('');

  // Logs & Messages
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [messages, setMessages] = useState<ContactMessageItem[]>([]);

  useEffect(() => {
    apiFetch<PublicStoreInfo>('/api/v1/admin/settings')
      .then(setForm)
      .catch(() => setForm(null));
    apiFetch<ContactMessageItem[]>('/api/v1/admin/contact-messages?limit=30')
      .then((res) => setMessages(Array.isArray(res) ? res : []))
      .catch(() => setMessages([]));
    if (hasPermission('audit.read')) {
      apiFetch<AuditLogEntry[]>('/api/v1/admin/audit-logs?limit=50')
        .then((res) => setAuditLogs(Array.isArray(res) ? res : []))
        .catch(() => setAuditLogs([]));
    }
  }, [hasPermission]);

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form) return;
    setSaving(true);
    try {
      const updated = await apiFetch<PublicStoreInfo>('/api/v1/admin/settings', {
        method: 'PATCH',
        body: JSON.stringify({
          business_name: form.business_name,
          business_email: form.business_email,
          business_phone: form.business_phone,
          whatsapp_number: form.whatsapp_number,
          business_address: form.business_address,
          shipping_fee_inr: Number(form.shipping_fee_inr),
          free_shipping_threshold_inr: Number(form.free_shipping_threshold_inr),
          cod_enabled: form.cod_enabled,
          upi_manual_enabled: form.upi_manual_enabled,
          upi_vpa: form.upi_vpa,
          upi_payee_name: form.upi_payee_name,
          newsletter_enabled: form.newsletter_enabled,
          google_maps_embed_url: form.google_maps_embed_url,
          reservation_hold_minutes: Number(form.reservation_hold_minutes ?? 15),
          crm_reminder_min_days: Number(form.crm_reminder_min_days ?? 10),
          crm_reminder_max_days: Number(form.crm_reminder_max_days ?? 25),
          ntfy_topic_url: form.ntfy_topic_url ?? '',
          promo_banner_enabled: Boolean(form.promo_banner_enabled),
          promo_banner_text: form.promo_banner_text ?? '',
          support_hours: form.support_hours ?? '',
          support_notes: form.support_notes ?? '',
        }),
      });
      setForm(updated);
      await refreshStoreInfo();
      showToast('Store settings saved.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save settings.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleInitTotp = async () => {
    const res = await apiFetch<{ secret: string; otpauth_uri: string }>(
      '/api/v1/admin/auth/totp/setup',
      { method: 'POST' }
    );
    setTotpSetup(res);
  };

  const handleVerifyTotp = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch('/api/v1/admin/auth/totp/verify', {
        method: 'POST',
        body: JSON.stringify({ code: totpCode.trim() }),
      });
      setTotpSetup(null);
      setTotpCode('');
      await refreshAdmin();
      showToast('TOTP 2FA enabled on your admin account.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Invalid TOTP code.', 'error');
    }
  };

  const handleDisableTotp = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch('/api/v1/admin/auth/totp/disable', {
        method: 'POST',
        body: JSON.stringify({ code: totpCode.trim() }),
      });
      setTotpCode('');
      await refreshAdmin();
      showToast('TOTP 2FA disabled.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Invalid TOTP code.', 'error');
    }
  };

  return (
    <AdminLayout>
      <SEOHead
        title="Admin — Settings & Security"
        description="Configure store contact details, shipping, UPI/COD options, TOTP 2FA, and inspect audit logs."
        canonicalPath="/admin/settings"
        noIndex
      />

      <h1 className="text-3xl font-bold">Store Settings &amp; Security</h1>

      <div className="mt-6 grid gap-8 lg:grid-cols-3">
        {form && (
          <form onSubmit={handleSaveSettings} className="card-surface space-y-4 p-6 lg:col-span-2">
            <h2 className="text-xl font-bold">Business, Shipping &amp; Payment Configuration</h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold">Business Name</label>
                <input
                  type="text"
                  required
                  value={form.business_name}
                  onChange={(e) => setForm({ ...form, business_name: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Business Email</label>
                <input
                  type="email"
                  value={form.business_email}
                  onChange={(e) => setForm({ ...form, business_email: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Phone Number</label>
                <input
                  type="text"
                  value={form.business_phone}
                  onChange={(e) => setForm({ ...form, business_phone: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">WhatsApp Number (with country code)</label>
                <input
                  type="text"
                  placeholder="+919876543210"
                  value={form.whatsapp_number}
                  onChange={(e) => setForm({ ...form, whatsapp_number: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold">Physical Business Address</label>
                <input
                  type="text"
                  value={form.business_address}
                  onChange={(e) => setForm({ ...form, business_address: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Shipping Fee (INR)</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={form.shipping_fee_inr}
                  onChange={(e) => setForm({ ...form, shipping_fee_inr: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">
                  Free Shipping Threshold (INR, 0 to disable)
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={form.free_shipping_threshold_inr}
                  onChange={(e) =>
                    setForm({ ...form, free_shipping_threshold_inr: e.target.value })
                  }
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Merchant UPI ID (Optional)</label>
                <input
                  type="text"
                  placeholder="merchant@upi"
                  value={form.upi_vpa}
                  onChange={(e) => setForm({ ...form, upi_vpa: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">UPI Payee Name</label>
                <input
                  type="text"
                  value={form.upi_payee_name}
                  onChange={(e) => setForm({ ...form, upi_payee_name: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold">
                  Google Maps Embed HTTPS URL (Optional)
                </label>
                <input
                  type="url"
                  placeholder="https://www.google.com/maps/embed?..."
                  value={form.google_maps_embed_url}
                  onChange={(e) => setForm({ ...form, google_maps_embed_url: e.target.value })}
                  className="input-field mt-1"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold">
                  Checkout Stock Lock Window (10–15 Mins)
                </label>
                <input
                  type="number"
                  min={5}
                  max={60}
                  value={form.reservation_hold_minutes ?? 15}
                  onChange={(e) =>
                    setForm({ ...form, reservation_hold_minutes: Number(e.target.value) })
                  }
                  className="input-field mt-1"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold">CRM Min Days</label>
                  <input
                    type="number"
                    min={1}
                    max={24}
                    value={form.crm_reminder_min_days ?? 10}
                    onChange={(e) =>
                      setForm({ ...form, crm_reminder_min_days: Number(e.target.value) })
                    }
                    className="input-field mt-1"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold">CRM Max Days</label>
                  <input
                    type="number"
                    min={2}
                    max={90}
                    value={form.crm_reminder_max_days ?? 25}
                    onChange={(e) =>
                      setForm({ ...form, crm_reminder_max_days: Number(e.target.value) })
                    }
                    className="input-field mt-1"
                  />
                </div>
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold">
                  Mobile Push Webhook URL (Optional Free ntfy Topic)
                </label>
                <input
                  type="url"
                  placeholder="https://ntfy.sh/your-private-karnatik-topic"
                  value={form.ntfy_topic_url ?? ''}
                  onChange={(e) => setForm({ ...form, ntfy_topic_url: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Customer Support Hours</label>
                <input
                  type="text"
                  value={form.support_hours ?? ''}
                  onChange={(e) => setForm({ ...form, support_hours: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Support / Festival Promo Banner</label>
                <input
                  type="text"
                  placeholder="Use FESTIVAL27 for 10-15% off!"
                  value={form.promo_banner_text ?? ''}
                  onChange={(e) => setForm({ ...form, promo_banner_text: e.target.value })}
                  className="input-field mt-1"
                />
                <p className="mt-1 text-[11px] text-[var(--text-muted)]">
                  Set offer %, promo code, and timed countdown on Admin Dashboard → Top Storefront Offer Bar.
                </p>
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold">Support Policy / Return Notes</label>
                <input
                  type="text"
                  value={form.support_notes ?? ''}
                  onChange={(e) => setForm({ ...form, support_notes: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
            </div>

            <div className="flex flex-wrap gap-5 pt-2 text-xs">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.cod_enabled}
                  onChange={(e) => setForm({ ...form, cod_enabled: e.target.checked })}
                />
                Cash on Delivery Enabled
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.upi_manual_enabled}
                  onChange={(e) => setForm({ ...form, upi_manual_enabled: e.target.checked })}
                />
                Manual UPI Transfer Enabled
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.newsletter_enabled}
                  onChange={(e) => setForm({ ...form, newsletter_enabled: e.target.checked })}
                />
                Newsletter Form Enabled
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={Boolean(form.promo_banner_enabled)}
                  onChange={(e) => setForm({ ...form, promo_banner_enabled: e.target.checked })}
                />
                Promo Announcement Banner Enabled
              </label>
            </div>

            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Saving...' : 'Save Settings'}
            </button>
          </form>
        )}

        {/* Admin 2FA Card */}
        <div className="card-surface h-fit p-6">
          <div className="flex items-center gap-2 text-[var(--brand-primary)]">
            <ShieldCheck className="h-5 w-5" />
            <h2 className="text-xl font-bold text-[var(--text-primary)]">Admin TOTP 2FA</h2>
          </div>
          <p className="mt-2 text-xs text-[var(--text-muted)]">
            Protect your administrator login with an authenticator app (Google Authenticator, Aegis,
            Bitwarden).
          </p>

          {admin?.totp_enabled ? (
            <form onSubmit={handleDisableTotp} className="mt-4 space-y-3">
              <p className="rounded-lg bg-red-50 p-2.5 text-xs font-semibold text-red-900 dark:bg-red-950 dark:text-red-200">
                Two-Factor Authentication is ACTIVE.
              </p>
              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                required
                placeholder="Enter 6-digit code to disable"
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value)}
                className="input-field text-sm"
              />
              <button type="submit" className="btn-danger w-full text-xs">
                Disable 2FA
              </button>
            </form>
          ) : totpSetup ? (
            <form onSubmit={handleVerifyTotp} className="mt-4 space-y-3 text-xs">
              <p>Add this Base32 key to your authenticator app:</p>
              <code className="block break-all rounded-lg bg-[var(--bg-subtle)] p-2 font-mono">
                {totpSetup.secret}
              </code>
              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                required
                placeholder="Enter 6-digit code"
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value)}
                className="input-field text-sm"
              />
              <button type="submit" className="btn-primary w-full">
                Verify &amp; Activate 2FA
              </button>
            </form>
          ) : (
            <button type="button" onClick={() => void handleInitTotp()} className="btn-secondary mt-4 w-full text-xs">
              Configure TOTP 2FA
            </button>
          )}
        </div>
      </div>

      {/* Website Branding, Logo, Independent Favicon & Theme Colours */}
      {form && (
        <div className="mt-8 space-y-8">
          <BrandingThemeCard form={form} onUpdated={setForm} />
          <GstSettingsCard form={form} onUpdated={setForm} />
          <OurStorySettingsCard form={form} onUpdated={setForm} />
        </div>
      )}

      {/* Homepage Section Visibility Switches */}
      <div className="mt-8">
        <HomepageSectionsCard />
      </div>

      {/* Own Admin Username / Password & Create Additional Admins */}
      <div className="mt-8">
        <AdminAccessManager />
      </div>

      {/* Super-Admin Monthly Database Backups */}
      {admin?.role === 'super_admin' && (
        <div className="mt-8">
          <DatabaseBackupsCard />
        </div>
      )}

      {/* Contact Messages */}
      <div className="card-surface mt-8 p-6">
        <h2 className="text-xl font-bold">Customer Contact Inquiries</h2>
        <div className="mt-4 space-y-3 text-sm">
          {messages.length === 0 ? (
            <p className="text-[var(--text-muted)]">No contact form submissions yet.</p>
          ) : (
            messages.map((m) => (
              <div
                key={m.id}
                className="rounded-xl border border-[var(--border-subtle)] p-4"
              >
                <div className="flex flex-wrap justify-between gap-2">
                  <strong>
                    {m.subject} — {m.name} ({m.email})
                  </strong>
                  <span className="text-xs text-[var(--text-muted)]">
                    {new Date(m.created_at).toLocaleString('en-IN')}
                  </span>
                </div>
                <p className="mt-2 text-xs text-[var(--text-muted)]">{m.message}</p>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Audit Logs */}
      {hasPermission('audit.read') && (
        <div className="card-surface mt-8 p-6">
          <h2 className="text-xl font-bold">Security &amp; Operations Audit Logs</h2>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] uppercase text-[var(--text-muted)]">
                <tr>
                  <th className="py-2 pr-4">Time</th>
                  <th className="py-2 pr-4">Action</th>
                  <th className="py-2 pr-4">Role</th>
                  <th className="py-2 pr-4">Resource</th>
                  <th className="py-2">IP Address</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {auditLogs.map((log) => (
                  <tr key={log.id}>
                    <td className="py-2 pr-4 text-[var(--text-muted)]">
                      {new Date(log.created_at).toLocaleString('en-IN')}
                    </td>
                    <td className="py-2 pr-4 font-semibold">{log.action}</td>
                    <td className="py-2 pr-4">{log.actor_role || 'system'}</td>
                    <td className="py-2 pr-4">
                      {log.resource_type} {log.resource_id ? `(${log.resource_id.slice(0, 8)})` : ''}
                    </td>
                    <td className="py-2 text-[var(--text-muted)]">{log.ip_address || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </AdminLayout>
  );
}
