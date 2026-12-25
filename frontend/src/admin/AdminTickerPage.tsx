import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowDown, ArrowUp, Edit3, Plus, RefreshCw, Trash2, X } from 'lucide-react';
import { apiFetch } from '../api/client';
import { ConfirmModal } from '../components/ConfirmModal';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useToast } from '../context/ToastContext';
import type {
  HomepagePickerOptions,
  HomepageSettings,
  TickerAdminItem,
  TickerItemType,
} from '../types';
import { AdminLayout } from './AdminLayout';

function toInputDateTime(iso: string | null | undefined): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function AdminTickerPage() {
  const { hasPermission } = useAdminAuth();
  const { showToast } = useToast();
  const canManage = hasPermission('homepage.manage');

  const [items, setItems] = useState<TickerAdminItem[]>([]);
  const [settings, setSettings] = useState<HomepageSettings | null>(null);
  const [options, setOptions] = useState<HomepagePickerOptions>({ products: [], coupons: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<TickerAdminItem | null>(null);
  const [itemType, setItemType] = useState<TickerItemType>('text');
  const [label, setLabel] = useState('');
  const [linkUrl, setLinkUrl] = useState('');
  const [productId, setProductId] = useState('');
  const [couponId, setCouponId] = useState('');
  const [startsAt, setStartsAt] = useState('');
  const [endsAt, setEndsAt] = useState('');
  const [isActive, setIsActive] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<TickerAdminItem | null>(null);

  const loadAll = useCallback(async () => {
    if (!canManage) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [rows, cfg, opts] = await Promise.all([
        apiFetch<TickerAdminItem[]>('/api/v1/admin/ticker'),
        apiFetch<HomepageSettings>('/api/v1/admin/homepage-settings'),
        apiFetch<HomepagePickerOptions>('/api/v1/admin/homepage-options'),
      ]);
      setItems(Array.isArray(rows) ? rows : []);
      setSettings(cfg);
      setOptions(opts || { products: [], coupons: [] });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load scrolling ticker items.');
    } finally {
      setLoading(false);
    }
  }, [canManage]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const openCreate = () => {
    setEditing(null);
    setItemType('text');
    setLabel('');
    setLinkUrl('');
    setProductId('');
    setCouponId('');
    setStartsAt('');
    setEndsAt('');
    setIsActive(true);
    setModalOpen(true);
  };

  const openEdit = (t: TickerAdminItem) => {
    setEditing(t);
    setItemType(t.item_type);
    setLabel(t.label || '');
    setLinkUrl(t.link_url || '');
    setProductId(t.product_id || '');
    setCouponId(t.coupon_id || '');
    setStartsAt(toInputDateTime(t.starts_at));
    setEndsAt(toInputDateTime(t.ends_at));
    setIsActive(t.is_active);
    setModalOpen(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload = {
        item_type: itemType,
        label: label.trim(),
        link_url: itemType === 'text' || itemType === 'offer' ? linkUrl.trim() || null : null,
        product_id: itemType === 'product' ? productId || null : null,
        coupon_id: itemType === 'coupon' ? couponId || null : null,
        is_active: isActive,
        starts_at: startsAt ? new Date(startsAt).toISOString() : null,
        ends_at: endsAt ? new Date(endsAt).toISOString() : null,
      };
      if (editing) {
        await apiFetch(`/api/v1/admin/ticker/${editing.id}`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        });
        showToast('Ticker item updated.', 'success');
      } else {
        await apiFetch('/api/v1/admin/ticker', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        showToast('Ticker item added.', 'success');
      }
      setModalOpen(false);
      await loadAll();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save ticker item.', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggle = async (t: TickerAdminItem) => {
    try {
      const updated = await apiFetch<TickerAdminItem>(`/api/v1/admin/ticker/${t.id}/toggle`, {
        method: 'POST',
        body: JSON.stringify({ is_active: !t.is_active }),
      });
      setItems((prev) => prev.map((x) => (x.id === t.id ? updated : x)));
      showToast(`Ticker item ${updated.is_active ? 'activated' : 'hidden'}.`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to toggle item.', 'error');
    }
  };

  const handleMove = async (index: number, delta: -1 | 1) => {
    const nextIdx = index + delta;
    if (nextIdx < 0 || nextIdx >= items.length) return;
    const reordered = [...items];
    const [moved] = reordered.splice(index, 1);
    reordered.splice(nextIdx, 0, moved);
    setItems(reordered);
    try {
      const saved = await apiFetch<TickerAdminItem[]>('/api/v1/admin/ticker/reorder', {
        method: 'POST',
        body: JSON.stringify({ item_ids: reordered.map((x) => x.id) }),
      });
      setItems(saved);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to reorder items.', 'error');
      await loadAll();
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await apiFetch(`/api/v1/admin/ticker/${deleteTarget.id}`, { method: 'DELETE' });
      showToast('Ticker item deleted.', 'info');
      setDeleteTarget(null);
      await loadAll();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to delete item.', 'error');
    }
  };

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    setSavingSettings(true);
    try {
      const updated = await apiFetch<HomepageSettings>('/api/v1/admin/homepage-settings', {
        method: 'PATCH',
        body: JSON.stringify({
          home_ticker_enabled: settings.home_ticker_enabled,
          home_ticker_direction: settings.home_ticker_direction,
          home_ticker_speed_seconds: Number(settings.home_ticker_speed_seconds),
          home_ticker_separator: settings.home_ticker_separator,
        }),
      });
      setSettings(updated);
      showToast('Ticker settings saved.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save settings.', 'error');
    } finally {
      setSavingSettings(false);
    }
  };

  return (
    <AdminLayout>
      <SEOHead
        title="Admin — Scrolling Ticker"
        description="Manage homepage scrolling announcement, product, offer, and coupon ticker."
        canonicalPath="/admin/ticker"
        noIndex
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold">Scrolling Strip (Ticker)</h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Display announcements, live products, offers, or click-to-copy coupon codes. Coupon rules stay in{' '}
            <Link to="/admin/coupons" className="font-semibold text-[var(--brand-primary)] underline">
              /admin/coupons
            </Link>
            .
          </p>
        </div>
        {canManage && (
          <button type="button" onClick={openCreate} className="btn-primary px-4 py-2 text-xs">
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Add Item
          </button>
        )}
      </div>

      {!canManage ? (
        <div className="card-surface mt-6 p-6 text-sm text-[var(--text-muted)]">
          You do not have permission (`homepage.manage`) to manage the scrolling ticker.
        </div>
      ) : loading ? (
        <div className="card-surface mt-6 h-48 animate-pulse bg-[var(--bg-subtle)]" />
      ) : error ? (
        <div className="card-surface mt-6 flex items-center justify-between gap-4 border-red-200 bg-red-50/70 p-5 text-sm dark:border-red-900/50 dark:bg-red-950/30">
          <span className="text-[var(--status-danger)]">{error}</span>
          <button type="button" onClick={() => void loadAll()} className="btn-secondary px-3 py-1.5 text-xs">
            <RefreshCw className="h-3.5 w-3.5" /> Retry
          </button>
        </div>
      ) : (
        <div className="mt-6 space-y-6">
          {settings && (
            <form onSubmit={handleSaveSettings} className="card-surface p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-bold">Ticker Settings</h2>
                <Link to="/admin/settings" className="text-xs font-semibold text-[var(--brand-primary)] hover:underline">
                  All Homepage Sections →
                </Link>
              </div>
              <div className="mt-4 flex flex-wrap items-end gap-5 text-xs">
                <label className="flex items-center gap-2 font-semibold">
                  <input
                    type="checkbox"
                    checked={settings.home_ticker_enabled}
                    onChange={(e) =>
                      setSettings({ ...settings, home_ticker_enabled: e.target.checked })
                    }
                    className="h-4 w-4 accent-[var(--brand-primary)]"
                  />
                  Section Enabled
                </label>
                <div>
                  <label className="block font-semibold">Direction</label>
                  <select
                    value={settings.home_ticker_direction}
                    onChange={(e) =>
                      setSettings({ ...settings, home_ticker_direction: e.target.value })
                    }
                    className="input-field mt-1 py-1.5"
                  >
                    <option value="rtl">Right to Left (Default)</option>
                    <option value="ltr">Left to Right</option>
                  </select>
                </div>
                <div>
                  <label className="block font-semibold">Loop Duration (seconds)</label>
                  <input
                    type="number"
                    min={8}
                    max={120}
                    value={settings.home_ticker_speed_seconds}
                    onChange={(e) =>
                      setSettings({
                        ...settings,
                        home_ticker_speed_seconds: Number(e.target.value),
                      })
                    }
                    className="input-field mt-1 w-24 py-1.5"
                  />
                </div>
                <div>
                  <label className="block font-semibold">Separator</label>
                  <input
                    type="text"
                    maxLength={12}
                    value={settings.home_ticker_separator}
                    onChange={(e) =>
                      setSettings({ ...settings, home_ticker_separator: e.target.value })
                    }
                    className="input-field mt-1 w-20 py-1.5 text-center"
                  />
                </div>
                <button type="submit" disabled={savingSettings} className="btn-primary px-4 py-2 text-xs">
                  {savingSettings ? 'Saving...' : 'Save Settings'}
                </button>
              </div>
            </form>
          )}

          <div className="card-surface overflow-x-auto">
            {items.length === 0 ? (
              <div className="p-10 text-center text-sm text-[var(--text-muted)]">
                No ticker items yet. Add text, a product link, an offer, or a coupon code.
              </div>
            ) : (
              <table className="w-full min-w-[680px] text-left text-xs">
                <thead className="border-b border-[var(--border-subtle)] uppercase text-[var(--text-muted)]">
                  <tr>
                    <th className="px-4 py-3">Order</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3">Content</th>
                    <th className="px-4 py-3">Schedule</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {items.map((item, idx) => (
                    <tr key={item.id}>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-1">
                          <span className="w-5 font-bold">{idx + 1}</span>
                          <button
                            type="button"
                            disabled={idx === 0}
                            onClick={() => void handleMove(idx, -1)}
                            aria-label="Move ticker item up"
                            className="rounded border border-[var(--border-subtle)] p-1 disabled:opacity-30"
                          >
                            <ArrowUp className="h-3 w-3" />
                          </button>
                          <button
                            type="button"
                            disabled={idx === items.length - 1}
                            onClick={() => void handleMove(idx, 1)}
                            aria-label="Move ticker item down"
                            className="rounded border border-[var(--border-subtle)] p-1 disabled:opacity-30"
                          >
                            <ArrowDown className="h-3 w-3" />
                          </button>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <span className="rounded-full bg-[var(--bg-subtle)] px-2.5 py-0.5 font-semibold uppercase">
                          {item.item_type}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <p className="font-bold text-[var(--text-primary)]">
                          {item.item_type === 'product'
                            ? item.label || item.product_name || 'Product'
                            : item.item_type === 'coupon'
                              ? item.label || item.coupon_code || 'Coupon'
                              : item.label}
                        </p>
                        {item.item_type === 'product' && item.product_slug && (
                          <p className="text-[10px] text-[var(--text-muted)]">
                            Links to /products/{item.product_slug}
                          </p>
                        )}
                        {item.item_type === 'coupon' && item.coupon_code && (
                          <p className="mt-0.5 text-[10px]">
                            <code className="font-mono font-bold">{item.coupon_code}</code>{' '}
                            {item.coupon_active_public === false ? (
                              <span className="font-semibold text-[var(--status-danger)]">
                                (Auto-hidden: expired, inactive, or full)
                              </span>
                            ) : (
                              <span className="text-emerald-700 dark:text-emerald-400">
                                (Live coupon)
                              </span>
                            )}
                          </p>
                        )}
                      </td>
                      <td className="px-4 py-3 text-[var(--text-muted)]">
                        {item.starts_at || item.ends_at ? (
                          <div>
                            {item.starts_at && <p>From: {new Date(item.starts_at).toLocaleDateString('en-IN')}</p>}
                            {item.ends_at && <p>To: {new Date(item.ends_at).toLocaleDateString('en-IN')}</p>}
                          </div>
                        ) : (
                          'Always'
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <button
                          type="button"
                          onClick={() => void handleToggle(item)}
                          className={`rounded-full px-2.5 py-1 text-[11px] font-bold ${
                            item.is_active
                              ? 'bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200'
                              : 'bg-[var(--bg-subtle)] text-[var(--text-muted)]'
                          }`}
                        >
                          {item.is_active ? 'Active' : 'Hidden'}
                        </button>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => openEdit(item)}
                            aria-label="Edit ticker item"
                            className="rounded-lg border border-[var(--border-subtle)] p-1.5 hover:bg-[var(--bg-subtle)]"
                          >
                            <Edit3 className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setDeleteTarget(item)}
                            aria-label="Delete ticker item"
                            className="rounded-lg border border-red-200 p-1.5 text-[var(--status-danger)] hover:bg-red-50 dark:border-red-900/50 dark:hover:bg-red-950/30"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {modalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={editing ? 'Edit ticker item' : 'Add ticker item'}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs"
          onClick={() => setModalOpen(false)}
        >
          <form
            onSubmit={handleSubmit}
            onClick={(e) => e.stopPropagation()}
            className="card-surface w-full max-w-md p-6 shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-3">
              <h2 className="font-serif text-xl font-bold">
                {editing ? 'Edit Ticker Item' : 'Add Ticker Item'}
              </h2>
              <button type="button" onClick={() => setModalOpen(false)} aria-label="Close modal">
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 space-y-4 text-xs">
              <div>
                <label className="block font-semibold">Item Type</label>
                <select
                  value={itemType}
                  onChange={(e) => setItemType(e.target.value as TickerItemType)}
                  className="input-field mt-1"
                >
                  <option value="text">Text</option>
                  <option value="product">Product (links to product page)</option>
                  <option value="offer">Offer (e.g. Deepavali Offer)</option>
                  <option value="coupon">Coupon (copy code on click)</option>
                </select>
              </div>

              {itemType === 'product' && (
                <div>
                  <label className="block font-semibold">Select Live Product</label>
                  <select
                    required
                    value={productId}
                    onChange={(e) => setProductId(e.target.value)}
                    className="input-field mt-1"
                  >
                    <option value="">Choose a product...</option>
                    {options.products.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} (₹{p.price_inr})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {itemType === 'coupon' && (
                <div>
                  <label className="block font-semibold">Select Existing Coupon</label>
                  <select
                    required
                    value={couponId}
                    onChange={(e) => setCouponId(e.target.value)}
                    className="input-field mt-1"
                  >
                    <option value="">Choose a coupon...</option>
                    {options.coupons.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.code} {c.is_live ? '— Live' : '— Inactive/Expired/Full'}
                      </option>
                    ))}
                  </select>
                  <p className="mt-1 text-[11px] text-[var(--text-muted)]">
                    Ticker auto-hides this coupon when expired, inactive, or out of slots.
                  </p>
                </div>
              )}

              <div>
                <label className="block font-semibold">
                  {itemType === 'product' || itemType === 'coupon'
                    ? 'Custom Label (optional)'
                    : 'Display Text (required)'}
                </label>
                <input
                  type="text"
                  maxLength={200}
                  required={itemType === 'text' || itemType === 'offer'}
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                  placeholder={
                    itemType === 'offer'
                      ? 'Deepavali Offer — Flat 15% Off Gift Boxes'
                      : 'Free shipping above ₹799'
                  }
                  className="input-field mt-1"
                />
              </div>

              {(itemType === 'text' || itemType === 'offer') && (
                <div>
                  <label className="block font-semibold">Optional Link URL</label>
                  <input
                    type="text"
                    maxLength={500}
                    value={linkUrl}
                    onChange={(e) => setLinkUrl(e.target.value)}
                    placeholder="/shop"
                    className="input-field mt-1"
                  />
                </div>
              )}

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block font-semibold">Start Date (optional)</label>
                  <input
                    type="datetime-local"
                    value={startsAt}
                    onChange={(e) => setStartsAt(e.target.value)}
                    className="input-field mt-1"
                  />
                </div>
                <div>
                  <label className="block font-semibold">End Date (optional)</label>
                  <input
                    type="datetime-local"
                    value={endsAt}
                    onChange={(e) => setEndsAt(e.target.value)}
                    className="input-field mt-1"
                  />
                </div>
              </div>

              <label className="flex items-center gap-2 font-semibold">
                <input
                  type="checkbox"
                  checked={isActive}
                  onChange={(e) => setIsActive(e.target.checked)}
                  className="h-4 w-4 accent-[var(--brand-primary)]"
                />
                Active on storefront
              </label>
            </div>

            <div className="mt-6 flex justify-end gap-2 border-t border-[var(--border-subtle)] pt-4">
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="btn-secondary px-4 py-2 text-xs"
              >
                Cancel
              </button>
              <button type="submit" disabled={submitting} className="btn-primary px-5 py-2 text-xs">
                {submitting ? 'Saving...' : editing ? 'Save Changes' : 'Add Item'}
              </button>
            </div>
          </form>
        </div>
      )}

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete Ticker Item?"
        message="This item will be removed from the scrolling storefront strip immediately."
        confirmLabel="Delete"
        danger
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void handleDelete()}
      />
    </AdminLayout>
  );
}
