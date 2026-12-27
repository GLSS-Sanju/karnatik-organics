import React, { useState } from 'react';
import { ReceiptText } from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { useStoreInfo } from '../context/StoreContext';
import { useToast } from '../context/ToastContext';
import type { PublicStoreInfo } from '../types';

interface GstSettingsCardProps {
  form: PublicStoreInfo;
  onUpdated: (next: PublicStoreInfo) => void;
}

export function GstSettingsCard({ form, onUpdated }: GstSettingsCardProps) {
  const { refreshStoreInfo } = useStoreInfo();
  const { showToast } = useToast();

  const [gstEnabled, setGstEnabled] = useState(Boolean(form.gst_enabled));
  const [gstin, setGstin] = useState(form.gstin || '');
  const [businessState, setBusinessState] = useState(form.business_state || 'Karnataka');
  const [defaultRate, setDefaultRate] = useState(String(form.default_gst_percent ?? '18.00'));
  const [priceMode, setPriceMode] = useState<'inclusive' | 'exclusive'>(
    form.gst_price_mode === 'exclusive' ? 'exclusive' : 'inclusive'
  );
  const [invoicePrefix, setInvoicePrefix] = useState(form.invoice_prefix || 'KO-INV');
  const [samplePrice, setSamplePrice] = useState('199');
  const [saving, setSaving] = useState(false);

  const parsedPrice = Math.max(0, Number.parseFloat(samplePrice) || 0);
  const parsedRate = Math.max(0, Math.min(28, Number.parseFloat(defaultRate) || 0));
  const previewTaxable =
    priceMode === 'exclusive'
      ? parsedPrice
      : parsedRate > 0
        ? parsedPrice / (1 + parsedRate / 100)
        : parsedPrice;
  const previewGst =
    priceMode === 'exclusive' ? parsedPrice * (parsedRate / 100) : parsedPrice - previewTaxable;
  const previewFinal = priceMode === 'exclusive' ? parsedPrice + previewGst : parsedPrice;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await apiFetch<PublicStoreInfo>('/api/v1/admin/settings', {
        method: 'PATCH',
        body: JSON.stringify({
          gst_enabled: gstEnabled,
          gstin: gstin.trim().toUpperCase(),
          business_state: businessState.trim() || 'Karnataka',
          default_gst_percent: Number(defaultRate || 0),
          gst_price_mode: priceMode,
          invoice_prefix: invoicePrefix.trim().toUpperCase() || 'KO-INV',
        }),
      });
      onUpdated(updated);
      await refreshStoreInfo();
      showToast('GST & billing settings saved.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save GST settings.', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="card-surface p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-bold">
            <ReceiptText className="h-5 w-5 text-[var(--brand-primary)]" />
            GST &amp; Tax Invoice Management
          </h2>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Configure GSTIN, default rate (e.g. 18%), inclusive/exclusive pricing, and automatic
            CGST/SGST (intra-state) vs IGST (inter-state) invoice snapshots. Old invoices never
            change when these settings are updated.
          </p>
        </div>
        <label className="inline-flex cursor-pointer items-center gap-2 rounded-full border border-[var(--border-subtle)] px-3 py-1.5 text-xs font-semibold">
          <input
            type="checkbox"
            checked={gstEnabled}
            onChange={(e) => setGstEnabled(e.target.checked)}
          />
          <span>{gstEnabled ? 'GST Enabled' : 'GST Disabled'}</span>
        </label>
      </div>

      <form onSubmit={handleSave} className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div>
          <label className="block text-xs font-semibold">Business GSTIN (15 chars)</label>
          <input
            type="text"
            maxLength={15}
            placeholder="29ABCDE1234F1Z5"
            value={gstin}
            onChange={(e) => setGstin(e.target.value.toUpperCase())}
            className="input-field mt-1 font-mono text-xs uppercase"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold">Business State (Origin)</label>
          <input
            type="text"
            required
            value={businessState}
            onChange={(e) => setBusinessState(e.target.value)}
            className="input-field mt-1"
            placeholder="Karnataka"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold">Default GST Rate (%)</label>
          <input
            type="number"
            min={0}
            max={28}
            step="0.01"
            value={defaultRate}
            onChange={(e) => setDefaultRate(e.target.value)}
            className="input-field mt-1"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold">Pricing Mode</label>
          <select
            value={priceMode}
            onChange={(e) => setPriceMode(e.target.value as 'inclusive' | 'exclusive')}
            className="input-field mt-1"
          >
            <option value="inclusive">GST Inclusive (extract from selling price)</option>
            <option value="exclusive">GST Exclusive (add GST on top of base price)</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold">Invoice Number Prefix</label>
          <input
            type="text"
            maxLength={16}
            value={invoicePrefix}
            onChange={(e) => setInvoicePrefix(e.target.value.toUpperCase())}
            className="input-field mt-1 font-mono text-xs uppercase"
          />
        </div>
        <div className="flex items-end">
          <button type="submit" disabled={saving} className="btn-primary w-full text-xs">
            {saving ? 'Saving...' : 'Save GST Settings'}
          </button>
        </div>
      </form>

      {/* Live GST Calculator Preview */}
      <div className="mt-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/60 p-4 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="font-bold">Live Sample Calculation Preview ({priceMode})</p>
          <label className="inline-flex items-center gap-2">
            <span className="text-[var(--text-muted)]">Sample Price (₹):</span>
            <input
              type="number"
              min={0}
              step="1"
              value={samplePrice}
              onChange={(e) => setSamplePrice(e.target.value)}
              className="w-24 rounded border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 py-1 text-xs"
            />
          </label>
        </div>
        <div className="mt-3 grid gap-2 sm:grid-cols-4">
          <div className="rounded-lg bg-[var(--bg-surface)] p-2.5">
            <span className="text-[var(--text-muted)]">Taxable Value</span>
            <p className="mt-0.5 font-bold">{formatInr(previewTaxable)}</p>
          </div>
          <div className="rounded-lg bg-[var(--bg-surface)] p-2.5">
            <span className="text-[var(--text-muted)]">CGST ({(parsedRate / 2).toFixed(2)}%)</span>
            <p className="mt-0.5 font-bold">{formatInr(previewGst / 2)}</p>
          </div>
          <div className="rounded-lg bg-[var(--bg-surface)] p-2.5">
            <span className="text-[var(--text-muted)]">SGST ({(parsedRate / 2).toFixed(2)}%)</span>
            <p className="mt-0.5 font-bold">{formatInr(previewGst / 2)}</p>
          </div>
          <div className="rounded-lg bg-[var(--bg-surface)] p-2.5">
            <span className="text-[var(--text-muted)]">Final Selling Price</span>
            <p className="mt-0.5 font-bold text-[var(--brand-primary)]">{formatInr(previewFinal)}</p>
          </div>
        </div>
      </div>
    </section>
  );
}
