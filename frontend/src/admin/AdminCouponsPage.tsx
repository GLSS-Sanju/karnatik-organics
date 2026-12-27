import React, { useEffect, useState } from 'react';
import { Sparkles, Tag, Trash2 } from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useToast } from '../context/ToastContext';
import type { CouponItem } from '../types';
import { AdminLayout } from './AdminLayout';

export function AdminCouponsPage() {
  const { hasPermission } = useAdminAuth();
  const { showToast } = useToast();

  const [coupons, setCoupons] = useState<CouponItem[]>([]);
  const [code, setCode] = useState('');
  const [description, setDescription] = useState('');
  const [discountMode, setDiscountMode] = useState<'fixed' | 'lucky_range'>('lucky_range');
  const [discountPercent, setDiscountPercent] = useState('10');
  const [luckyMin, setLuckyMin] = useState('10');
  const [luckyMax, setLuckyMax] = useState('15');
  const [minOrder, setMinOrder] = useState('0');
  const [maxRedemptions, setMaxRedemptions] = useState('10');
  const [singleUse, setSingleUse] = useState(true);
  const [isPromoted, setIsPromoted] = useState(true);
  const [validUntil, setValidUntil] = useState('');
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');

  const loadCoupons = async () => {
    const res = await apiFetch<CouponItem[]>('/api/v1/admin/coupons');
    setCoupons(Array.isArray(res) ? res : []);
  };

  useEffect(() => {
    if (hasPermission('coupons.manage')) {
      void loadCoupons().catch(() => setCoupons([]));
    }
  }, [hasPermission]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');

    const cleanedCode = code.trim().toUpperCase().replace(/[^A-Z0-9_-]/g, '');
    if (cleanedCode.length < 3) {
      const msg = 'Coupon code must be at least 3 letters or numbers.';
      setFormError(msg);
      showToast(msg, 'error');
      return;
    }

    const fixedPct = Number(discountPercent);
    const minPct = Number(luckyMin);
    const maxPct = Number(luckyMax);
    if (discountMode === 'fixed') {
      if (!Number.isFinite(fixedPct) || fixedPct < 1 || fixedPct > 90) {
        const msg = 'Discount percentage must be between 1 and 90.';
        setFormError(msg);
        showToast(msg, 'error');
        return;
      }
    } else {
      if (!Number.isFinite(minPct) || !Number.isFinite(maxPct) || minPct < 1 || maxPct > 90) {
        const msg = 'Lucky discount percentages must be between 1 and 90.';
        setFormError(msg);
        showToast(msg, 'error');
        return;
      }
      if (maxPct < minPct) {
        const msg = 'Lucky Max (%) cannot be less than Lucky Min (%).';
        setFormError(msg);
        showToast(msg, 'error');
        return;
      }
    }

    const minOrderVal = minOrder.trim() ? Number(minOrder) : 0;
    const maxRedempVal = maxRedemptions.trim() ? Number(maxRedemptions) : null;
    if (!Number.isFinite(minOrderVal) || minOrderVal < 0) {
      const msg = 'Min Order (INR) cannot be negative.';
      setFormError(msg);
      showToast(msg, 'error');
      return;
    }
    if (maxRedempVal !== null && (!Number.isInteger(maxRedempVal) || maxRedempVal < 1)) {
      const msg = 'Max Members Limit must be a whole number of at least 1.';
      setFormError(msg);
      showToast(msg, 'error');
      return;
    }

    setSaving(true);
    try {
      await apiFetch<CouponItem>('/api/v1/admin/coupons', {
        method: 'POST',
        body: JSON.stringify({
          code: cleanedCode,
          description: description.trim(),
          discount_mode: discountMode,
          discount_percent: discountMode === 'fixed' ? fixedPct : Math.max(1, Math.min(90, minPct)),
          lucky_min_percent: discountMode === 'lucky_range' ? minPct : fixedPct,
          lucky_max_percent: discountMode === 'lucky_range' ? maxPct : fixedPct,
          min_order_inr: minOrderVal,
          max_redemptions: maxRedempVal,
          single_use_per_user: singleUse,
          is_promoted: isPromoted,
          is_active: true,
          valid_until: validUntil ? `${validUntil}T23:59:59Z` : null,
        }),
      });
      await loadCoupons();
      showToast('Coupon created successfully.', 'success');
      setCode('');
      setDescription('');
      setFormError('');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Unable to create coupon.';
      setFormError(msg);
      showToast(msg, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleActive = async (c: CouponItem) => {
    try {
      await apiFetch(`/api/v1/admin/coupons/${c.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active: !c.is_active }),
      });
      await loadCoupons();
      showToast(`Coupon ${c.code} ${!c.is_active ? 'activated' : 'paused'}.`, 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Update failed.', 'error');
    }
  };

  const handleDelete = async (c: CouponItem) => {
    try {
      await apiFetch(`/api/v1/admin/coupons/${c.id}`, { method: 'DELETE' });
      await loadCoupons();
      showToast(`Coupon ${c.code} deleted.`, 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Delete failed.', 'error');
    }
  };

  return (
    <AdminLayout>
      <SEOHead
        title="Admin — Coupons & Offers"
        description="Manage single-use, limited-member, and lucky festival discount coupons."
        canonicalPath="/admin/coupons"
        noIndex
      />

      <h1 className="text-3xl font-bold">Festival Coupons &amp; Promotional Offers</h1>
      <p className="mt-1 text-xs text-[var(--text-muted)]">
        Create single-use promo codes, cap total member redemptions (e.g., first 10 members), or offer
        a fair 10%–15% lucky discount.
      </p>

      <div className="mt-6 grid gap-8 lg:grid-cols-3">
        <form onSubmit={handleCreate} className="card-surface space-y-4 p-6">
          <div className="flex items-center gap-2 text-[var(--brand-primary)]">
            <Tag className="h-5 w-5" />
            <h2 className="text-xl font-bold text-[var(--text-primary)]">Create Coupon Code</h2>
          </div>

          {formError && (
            <div
              role="alert"
              className="rounded-xl border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-900 dark:border-red-900 dark:bg-red-950/60 dark:text-red-200"
            >
              {formError}
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold">Coupon Code</label>
            <input
              type="text"
              required
              placeholder="FESTIVAL27"
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase())}
              className="input-field mt-1 uppercase"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold">Offer Description</label>
            <input
              type="text"
              required
              placeholder="Festival Offer — Get 10% to 15% Off"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="input-field mt-1"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold">Discount Mode</label>
            <select
              value={discountMode}
              onChange={(e) => setDiscountMode(e.target.value as 'fixed' | 'lucky_range')}
              className="input-field mt-1 text-sm"
            >
              <option value="lucky_range">Lucky Range (e.g. 10% to 15% Off)</option>
              <option value="fixed">Fixed Percentage</option>
            </select>
          </div>

          {discountMode === 'fixed' ? (
            <div>
              <label className="block text-xs font-semibold">Discount (%)</label>
              <input
                type="number"
                min="1"
                max="90"
                step="0.01"
                value={discountPercent}
                onChange={(e) => setDiscountPercent(e.target.value)}
                className="input-field mt-1"
              />
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold">Lucky Min (%)</label>
                <input
                  type="number"
                  min="1"
                  max="90"
                  value={luckyMin}
                  onChange={(e) => setLuckyMin(e.target.value)}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Lucky Max (%)</label>
                <input
                  type="number"
                  min="1"
                  max="90"
                  value={luckyMax}
                  onChange={(e) => setLuckyMax(e.target.value)}
                  className="input-field mt-1"
                />
              </div>
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold">Max Members Limit</label>
              <input
                type="number"
                min="1"
                placeholder="10 (blank = unlimited)"
                value={maxRedemptions}
                onChange={(e) => setMaxRedemptions(e.target.value)}
                className="input-field mt-1"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold">Min Order (INR)</label>
              <input
                type="number"
                min="0"
                step="0.01"
                value={minOrder}
                onChange={(e) => setMinOrder(e.target.value)}
                className="input-field mt-1"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold">Valid Until (Optional)</label>
            <input
              type="date"
              value={validUntil}
              onChange={(e) => setValidUntil(e.target.value)}
              className="input-field mt-1"
            />
          </div>

          <div className="space-y-2 text-xs">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={singleUse}
                onChange={(e) => setSingleUse(e.target.checked)}
              />
              Single use per customer account (strictly enforced)
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={isPromoted}
                onChange={(e) => setIsPromoted(e.target.checked)}
              />
              Promote on Storefront Deals &amp; Offers banner
            </label>
          </div>

          <button type="submit" disabled={saving} className="btn-primary w-full">
            {saving ? 'Creating...' : 'Publish Coupon Code'}
          </button>
        </form>

        <div className="card-surface p-6 lg:col-span-2">
          <h2 className="text-xl font-bold">Active &amp; Scheduled Coupons</h2>
          {coupons.length === 0 ? (
            <p className="mt-4 text-sm text-[var(--text-muted)]">No coupons created yet.</p>
          ) : (
            <div className="mt-4 space-y-3 text-sm">
              {coupons.map((c) => (
                <div
                  key={c.id}
                  className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[var(--border-subtle)] p-4"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-lg bg-[var(--accent-pastel)] px-2.5 py-0.5 font-mono font-bold text-[var(--brand-primary)]">
                        {c.code}
                      </span>
                      <span className="text-xs font-semibold text-amber-700 dark:text-amber-300 inline-flex items-center gap-1">
                        <Sparkles className="h-3.5 w-3.5" />
                        {c.discount_mode === 'lucky_range'
                          ? `${c.lucky_min_percent}% – ${c.lucky_max_percent}% Lucky`
                          : `${c.discount_percent}% Off`}
                      </span>
                      {c.single_use_per_user && (
                        <span className="rounded-full bg-[var(--bg-subtle)] px-2 py-0.5 text-[11px]">
                          1x / customer
                        </span>
                      )}
                      {c.is_promoted && (
                        <span className="rounded-full bg-red-100 px-2 py-0.5 text-[11px] font-semibold text-red-800 dark:bg-red-950 dark:text-red-200">
                          Promoted
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-xs text-[var(--text-muted)]">{c.description}</p>
                    <p className="mt-1 text-xs">
                      Redeemed:{' '}
                      <strong>
                        {c.redemptions_count}
                        {c.max_redemptions ? ` / ${c.max_redemptions} members` : ' (Unlimited)'}
                      </strong>
                      {Number.parseFloat(c.min_order_inr) > 0 &&
                        ` • Min order ${formatInr(c.min_order_inr)}`}
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => void handleToggleActive(c)}
                      className="btn-secondary px-3 py-1 text-xs"
                    >
                      {c.is_active ? 'Pause' : 'Activate'}
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDelete(c)}
                      aria-label={`Delete ${c.code}`}
                      className="btn-secondary px-2.5 py-1 text-xs text-[var(--status-danger)]"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AdminLayout>
  );
}
