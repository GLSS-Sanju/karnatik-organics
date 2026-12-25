import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Banknote,
  Clock,
  IndianRupee,
  Plus,
  ShieldAlert,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useStoreInfo } from '../context/StoreContext';
import { useToast } from '../context/ToastContext';
import type { DataResetResult, InvestmentEntry, InvestmentSummary } from '../types';

interface AdminSuperOpsPanelProps {
  onDataResetComplete?: () => void;
}

const CATEGORY_LABELS: Record<InvestmentEntry['category'], string> = {
  raw_materials: 'Oils, Butters & Clays',
  packaging: 'Packaging & Labels',
  equipment: 'Moulds & Tools',
  marketing: 'Marketing & Promos',
  operations: 'Batch Operations',
  other: 'Other Investment',
};

function toDatetimeLocalValue(iso: string | null | undefined): string {
  if (!iso) return '';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return '';
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

function toIsoOrNull(localVal: string): string | null {
  const trimmed = localVal.trim();
  if (!trimmed) return null;
  const parsed = new Date(trimmed);
  return Number.isNaN(parsed.getTime()) ? null : parsed.toISOString();
}

export function AdminSuperOpsPanel({ onDataResetComplete }: AdminSuperOpsPanelProps) {
  const { admin, hasPermission } = useAdminAuth();
  const { storeInfo, refreshStoreInfo } = useStoreInfo();
  const { showToast } = useToast();

  const canManageOffers = hasPermission('coupons.manage');
  const canManageInvestments = hasPermission('investments.manage');
  const canResetData = hasPermission('data.reset');

  // --- 1. Live Storefront Top Offer Bar State ---
  const [promoEnabled, setPromoEnabled] = useState(Boolean(storeInfo.promo_banner_enabled));
  const [promoPercent, setPromoPercent] = useState(String(storeInfo.promo_offer_percent ?? '0'));
  const [promoCode, setPromoCode] = useState(storeInfo.promo_offer_code ?? '');
  const [promoText, setPromoText] = useState(storeInfo.promo_banner_text ?? '');
  const [promoStartsAt, setPromoStartsAt] = useState(toDatetimeLocalValue(storeInfo.promo_starts_at));
  const [promoEndsAt, setPromoEndsAt] = useState(toDatetimeLocalValue(storeInfo.promo_ends_at));
  const [savingPromo, setSavingPromo] = useState(false);

  useEffect(() => {
    setPromoEnabled(Boolean(storeInfo.promo_banner_enabled));
    setPromoPercent(String(storeInfo.promo_offer_percent ?? '0'));
    setPromoCode(storeInfo.promo_offer_code ?? '');
    setPromoText(storeInfo.promo_banner_text ?? '');
    setPromoStartsAt(toDatetimeLocalValue(storeInfo.promo_starts_at));
    setPromoEndsAt(toDatetimeLocalValue(storeInfo.promo_ends_at));
  }, [storeInfo]);

  // --- 2. Super-Admin Soap Investment Ledger State ---
  const [investments, setInvestments] = useState<InvestmentSummary | null>(null);
  const [invTitle, setInvTitle] = useState('');
  const [invCategory, setInvCategory] = useState<InvestmentEntry['category']>('raw_materials');
  const [invAmount, setInvAmount] = useState('');
  const [invNotes, setInvNotes] = useState('');
  const [savingInv, setSavingInv] = useState(false);

  // --- 3. Super-Admin Reset / Delete All Data State ---
  const [resetScope, setResetScope] = useState<
    'orders_and_logs' | 'customers_and_orders' | 'full_factory_wipe'
  >('orders_and_logs');
  const [resetPassword, setResetPassword] = useState('');
  const [resetTotp, setResetTotp] = useState('');
  const [resetPhrase, setResetPhrase] = useState('');
  const [resetBusy, setResetBusy] = useState(false);
  const [lastResetMessage, setLastResetMessage] = useState<string | null>(null);

  const loadInvestments = async () => {
    if (!canManageInvestments) return;
    try {
      const summary = await apiFetch<InvestmentSummary>('/api/v1/admin/investments');
      setInvestments(summary);
    } catch {
      setInvestments(null);
    }
  };

  useEffect(() => {
    void loadInvestments();
  }, [canManageInvestments]);

  const handleSavePromoBanner = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingPromo(true);
    try {
      await apiFetch('/api/v1/admin/promo-banner', {
        method: 'PATCH',
        body: JSON.stringify({
          promo_banner_enabled: promoEnabled,
          promo_offer_percent: Number(promoPercent || 0),
          promo_offer_code: promoCode.trim().toUpperCase(),
          promo_banner_text: promoText.trim(),
          promo_starts_at: toIsoOrNull(promoStartsAt),
          promo_ends_at: toIsoOrNull(promoEndsAt),
        }),
      });
      await refreshStoreInfo();
      showToast('Top storefront offer bar updated live.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update offer bar.', 'error');
    } finally {
      setSavingPromo(false);
    }
  };

  const handleAddInvestment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!invTitle.trim() || !invAmount) return;
    setSavingInv(true);
    try {
      await apiFetch<InvestmentEntry>('/api/v1/admin/investments', {
        method: 'POST',
        body: JSON.stringify({
          title: invTitle.trim(),
          category: invCategory,
          amount_inr: Number(invAmount),
          notes: invNotes.trim() || null,
        }),
      });
      setInvTitle('');
      setInvAmount('');
      setInvNotes('');
      await loadInvestments();
      onDataResetComplete?.();
      showToast('Soap investment entry recorded.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Could not save investment.', 'error');
    } finally {
      setSavingInv(false);
    }
  };

  const handleDeleteInvestment = async (id: string) => {
    try {
      await apiFetch(`/api/v1/admin/investments/${id}`, { method: 'DELETE' });
      await loadInvestments();
      onDataResetComplete?.();
      showToast('Investment entry removed.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to delete entry.', 'error');
    }
  };

  const expectedPhrase = resetScope === 'full_factory_wipe' ? 'DELETE ALL DATA' : 'RESET DATA';

  const handleDataReset = async (e: React.FormEvent) => {
    e.preventDefault();
    if (resetPhrase.trim().toUpperCase() !== expectedPhrase) {
      showToast(`Type "${expectedPhrase}" exactly to confirm.`, 'error');
      return;
    }
    setResetBusy(true);
    try {
      const res = await apiFetch<DataResetResult>('/api/v1/admin/data-reset', {
        method: 'POST',
        body: JSON.stringify({
          scope: resetScope,
          current_password: resetPassword,
          totp_code: resetTotp.trim() || null,
          confirm_text: resetPhrase.trim().toUpperCase(),
        }),
      });
      setResetPassword('');
      setResetTotp('');
      setResetPhrase('');
      setLastResetMessage(res.message);
      await loadInvestments();
      onDataResetComplete?.();
      showToast(res.message, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Data reset rejected.', 'error');
    } finally {
      setResetBusy(false);
    }
  };

  if (!canManageOffers && !canManageInvestments && !canResetData) {
    return null;
  }

  return (
    <div className="space-y-6">
      {/* 1. Timed Top Storefront Offer Bar Controller */}
      {canManageOffers && (
        <section className="card-surface p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="flex items-center gap-2 text-lg font-bold">
                <Sparkles className="h-5 w-5 text-[#C6A65B]" />
                Live Top Storefront Offer Bar &amp; Timer
              </h2>
              <p className="mt-0.5 text-xs text-[var(--text-muted)]">
                Control the customer-facing announcement strip percentage offer, coupon code, and active time window in real time.
              </p>
            </div>
            <span
              className={`rounded-full px-3 py-1 text-xs font-bold ${
                storeInfo.promo_offer_live
                  ? 'bg-emerald-100 text-emerald-900'
                  : 'bg-slate-100 text-slate-700'
              }`}
            >
              {storeInfo.promo_offer_live ? 'LIVE ON STOREFRONT' : 'INACTIVE / SCHEDULED'}
            </span>
          </div>

          <form onSubmit={handleSavePromoBanner} className="mt-4 grid gap-3 sm:grid-cols-6">
            <label className="flex items-center gap-2 text-xs font-semibold sm:col-span-6">
              <input
                type="checkbox"
                checked={promoEnabled}
                onChange={(e) => setPromoEnabled(e.target.checked)}
              />
              Enable Top Storefront Offer Strip
            </label>

            <div className="sm:col-span-1">
              <label htmlFor="promo-percent" className="block text-xs font-semibold">
                Offer %
              </label>
              <input
                id="promo-percent"
                type="number"
                min="0"
                max="90"
                step="0.5"
                value={promoPercent}
                onChange={(e) => setPromoPercent(e.target.value)}
                className="input-field mt-1 text-sm"
              />
            </div>

            <div className="sm:col-span-1">
              <label htmlFor="promo-code" className="block text-xs font-semibold">
                Promo Code
              </label>
              <input
                id="promo-code"
                type="text"
                maxLength={32}
                placeholder="FESTIVAL27"
                value={promoCode}
                onChange={(e) => setPromoCode(e.target.value.toUpperCase())}
                className="input-field mt-1 text-sm uppercase"
              />
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="promo-text" className="block text-xs font-semibold">
                Headline Banner Message
              </label>
              <input
                id="promo-text"
                type="text"
                maxLength={255}
                placeholder="Festival Offer: Flat 15% OFF handmade soaps!"
                value={promoText}
                onChange={(e) => setPromoText(e.target.value)}
                className="input-field mt-1 text-sm"
              />
            </div>

            <div className="sm:col-span-1">
              <label htmlFor="promo-start" className="flex items-center gap-1 text-xs font-semibold">
                <Clock className="h-3.5 w-3.5" /> Starts
              </label>
              <input
                id="promo-start"
                type="datetime-local"
                value={promoStartsAt}
                onChange={(e) => setPromoStartsAt(e.target.value)}
                className="input-field mt-1 text-xs"
              />
            </div>

            <div className="sm:col-span-1">
              <label htmlFor="promo-end" className="flex items-center gap-1 text-xs font-semibold">
                <Clock className="h-3.5 w-3.5" /> Ends
              </label>
              <input
                id="promo-end"
                type="datetime-local"
                value={promoEndsAt}
                onChange={(e) => setPromoEndsAt(e.target.value)}
                className="input-field mt-1 text-xs"
              />
            </div>

            <div className="sm:col-span-6 flex flex-wrap items-center justify-between gap-2 pt-1">
              <p className="text-[11px] text-[var(--text-muted)]">
                Leave Start/End empty for an always-on announcement while enabled.
              </p>
              <button type="submit" disabled={savingPromo} className="btn-primary px-4 py-2 text-xs">
                {savingPromo ? 'Updating Offer...' : 'Publish Top Offer'}
              </button>
            </div>
          </form>
        </section>
      )}

      {/* 2. Super-Admin Only Soap Investment vs Sales Ledger */}
      {canManageInvestments && investments && (
        <section className="card-surface p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="flex items-center gap-2 text-lg font-bold">
                <Banknote className="h-5 w-5 text-[var(--brand-primary)]" />
                Super-Admin Investment vs Sales Ledger
              </h2>
              <p className="mt-0.5 text-xs text-[var(--text-muted)]">
                Restricted to Super Admin ({admin?.display_name}). Track capital invested in soaps, raw materials, packaging, and compare against realized sales.
              </p>
            </div>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3.5">
              <p className="text-[11px] font-semibold text-[var(--text-muted)]">Total Soap Invested</p>
              <p className="mt-1 font-serif text-xl font-bold text-[var(--text-primary)]">
                {formatInr(investments.total_invested_inr)}
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3.5">
              <p className="text-[11px] font-semibold text-[var(--text-muted)]">Net Product Sales</p>
              <p className="mt-1 font-serif text-xl font-bold text-emerald-700 dark:text-emerald-300">
                {formatInr(investments.total_sales_inr)}
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3.5">
              <p className="text-[11px] font-semibold text-[var(--text-muted)]">Unsold Stock Cost Value</p>
              <p className="mt-1 font-serif text-xl font-bold">
                {formatInr(investments.inventory_cost_value_inr)}
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3.5">
              <p className="text-[11px] font-semibold text-[var(--text-muted)]">Order Net Profit / Loss</p>
              <p className="mt-1 font-serif text-xl font-bold text-[var(--brand-primary)]">
                {Number(investments.net_loss_inr) > 0
                  ? `-${formatInr(investments.net_loss_inr)}`
                  : `+${formatInr(investments.net_profit_inr)}`}
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3.5">
              <p className="text-[11px] font-semibold text-[var(--text-muted)]">Sales vs Capital ROI</p>
              <p
                className={`mt-1 font-serif text-xl font-bold ${
                  Number(investments.investment_net_balance_inr) >= 0
                    ? 'text-emerald-700 dark:text-emerald-300'
                    : 'text-amber-700 dark:text-amber-300'
                }`}
              >
                {Number(investments.investment_net_balance_inr) >= 0 ? '+' : ''}
                {formatInr(investments.investment_net_balance_inr)}
              </p>
            </div>
          </div>

          <form onSubmit={handleAddInvestment} className="mt-5 grid gap-3 sm:grid-cols-5">
            <input
              type="text"
              required
              placeholder="Expense title (e.g. Cold-pressed coconut oil batch)"
              value={invTitle}
              onChange={(e) => setInvTitle(e.target.value)}
              className="input-field text-xs sm:col-span-2"
            />
            <select
              value={invCategory}
              onChange={(e) => setInvCategory(e.target.value as InvestmentEntry['category'])}
              className="input-field text-xs"
            >
              {Object.entries(CATEGORY_LABELS).map(([k, label]) => (
                <option key={k} value={k}>
                  {label}
                </option>
              ))}
            </select>
            <div className="relative">
              <IndianRupee className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[var(--text-muted)]" />
              <input
                type="number"
                required
                min="0.01"
                step="0.01"
                placeholder="Amount (INR)"
                value={invAmount}
                onChange={(e) => setInvAmount(e.target.value)}
                className="input-field pl-7 text-xs"
              />
            </div>
            <button type="submit" disabled={savingInv} className="btn-primary text-xs">
              <Plus className="h-3.5 w-3.5" />
              {savingInv ? 'Adding...' : 'Add Investment'}
            </button>
            <input
              type="text"
              placeholder="Optional supplier / batch notes"
              value={invNotes}
              onChange={(e) => setInvNotes(e.target.value)}
              className="input-field text-xs sm:col-span-5"
            />
          </form>

          {investments.entries.length > 0 && (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
                    <th className="py-2 pr-3">Title</th>
                    <th className="py-2 pr-3">Category</th>
                    <th className="py-2 pr-3">Amount</th>
                    <th className="py-2 pr-3">Date</th>
                    <th className="py-2 text-right">Remove</th>
                  </tr>
                </thead>
                <tbody>
                  {investments.entries.slice(0, 12).map((entry) => (
                    <tr key={entry.id} className="border-b border-[var(--border-subtle)] last:border-none">
                      <td className="py-2 pr-3 font-medium">
                        {entry.title}
                        {entry.notes ? (
                          <span className="block text-[11px] text-[var(--text-muted)]">{entry.notes}</span>
                        ) : null}
                      </td>
                      <td className="py-2 pr-3 text-[var(--text-muted)]">
                        {CATEGORY_LABELS[entry.category] || entry.category}
                      </td>
                      <td className="py-2 pr-3 font-semibold">{formatInr(entry.amount_inr)}</td>
                      <td className="py-2 pr-3 text-[var(--text-muted)]">
                        {new Date(entry.invested_at).toLocaleDateString('en-IN')}
                      </td>
                      <td className="py-2 text-right">
                        <button
                          type="button"
                          onClick={() => void handleDeleteInvestment(entry.id)}
                          aria-label={`Delete ${entry.title}`}
                          className="inline-flex items-center rounded p-1 text-red-700 hover:bg-red-50 dark:text-red-300"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {/* 3. Super-Admin Only Reset / Remove / Delete All Data */}
      {canResetData && (
        <section className="card-surface border-red-300/70 bg-red-50/40 p-6 dark:border-red-900/50 dark:bg-red-950/20">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="flex items-center gap-2 text-lg font-bold text-red-900 dark:text-red-200">
                <ShieldAlert className="h-5 w-5 text-red-700 dark:text-red-300" />
                Super-Admin Data Reset &amp; Factory Wipe
              </h2>
              <p className="mt-1 text-xs text-[var(--text-muted)]">
                Permanently remove test orders, customers, or full catalog &amp; investment records before going live. Your active Super Admin login, RBAC roles, and Store Settings always remain intact.
              </p>
            </div>
            <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-3 py-1 text-[11px] font-bold text-red-900">
              <AlertTriangle className="h-3.5 w-3.5" />
              Irreversible Action
            </span>
          </div>

          <form onSubmit={handleDataReset} className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="lg:col-span-4 flex flex-wrap gap-3 text-xs">
              <label className="flex items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2 font-medium">
                <input
                  type="radio"
                  name="resetScope"
                  checked={resetScope === 'orders_and_logs'}
                  onChange={() => setResetScope('orders_and_logs')}
                />
                Clear Orders, Payments, Reviews &amp; Logs (Keep Customers &amp; Products)
              </label>
              <label className="flex items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2 font-medium">
                <input
                  type="radio"
                  name="resetScope"
                  checked={resetScope === 'customers_and_orders'}
                  onChange={() => setResetScope('customers_and_orders')}
                />
                Clear Customers, CRM &amp; Orders (Keep Products)
              </label>
              <label className="flex items-center gap-2 rounded-lg border border-red-300 bg-[var(--bg-surface)] px-3 py-2 font-semibold text-red-800 dark:text-red-300">
                <input
                  type="radio"
                  name="resetScope"
                  checked={resetScope === 'full_factory_wipe'}
                  onChange={() => setResetScope('full_factory_wipe')}
                />
                Delete All Data Including Products, Coupons &amp; Investments
              </label>
            </div>

            <div>
              <label htmlFor="reset-password" className="block text-xs font-semibold">
                Super Admin Password *
              </label>
              <input
                id="reset-password"
                type="password"
                required
                value={resetPassword}
                onChange={(e) => setResetPassword(e.target.value)}
                className="input-field mt-1 text-xs"
                placeholder="Confirm password"
              />
            </div>

            <div>
              <label htmlFor="reset-totp" className="block text-xs font-semibold">
                TOTP 2FA Code {admin?.totp_enabled ? '*' : '(If Enabled)'}
              </label>
              <input
                id="reset-totp"
                type="text"
                inputMode="numeric"
                maxLength={8}
                required={Boolean(admin?.totp_enabled)}
                value={resetTotp}
                onChange={(e) => setResetTotp(e.target.value)}
                className="input-field mt-1 text-xs"
                placeholder="6-digit authenticator code"
              />
            </div>

            <div>
              <label htmlFor="reset-phrase" className="block text-xs font-semibold">
                Type <code>{expectedPhrase}</code> *
              </label>
              <input
                id="reset-phrase"
                type="text"
                required
                value={resetPhrase}
                onChange={(e) => setResetPhrase(e.target.value)}
                className="input-field mt-1 text-xs font-mono"
                placeholder={expectedPhrase}
              />
            </div>

            <div className="flex items-end">
              <button
                type="submit"
                disabled={resetBusy}
                className="btn-danger w-full justify-center py-2.5 text-xs"
              >
                <Trash2 className="h-3.5 w-3.5" />
                {resetBusy
                  ? 'Executing Reset...'
                  : resetScope === 'full_factory_wipe'
                    ? 'Delete All Store Data'
                    : 'Reset Selected Data'}
              </button>
            </div>
          </form>

          {lastResetMessage && (
            <p className="mt-3 text-xs font-semibold text-emerald-800 dark:text-emerald-300">
              {lastResetMessage}
            </p>
          )}
        </section>
      )}
    </div>
  );
}
