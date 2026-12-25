import { useCallback, useEffect, useState } from 'react';
import { Gift, Plus, Save, Trash2 } from 'lucide-react';
import { apiFetch } from '../api/client';
import { SEOHead } from '../components/SEOHead';
import { SpinWheelSvg } from '../components/SpinWheelWidget';
import { useToast } from '../context/ToastContext';
import type { AdminSpinWheelConfig, SpinPrizeType } from '../types';
import { AdminLayout } from './AdminLayout';

const PALETTE = ['#183D27', '#B45309', '#991B1B', '#15803D', '#1E3A8A', '#9D174D', '#6B7280', '#047857'];

interface SliceDraft {
  label: string;
  prize_type: SpinPrizeType;
  discount_percent: string;
  reward_note: string;
  color_hex: string;
  weight: number;
}

export function AdminSpinWheelPage() {
  const { showToast } = useToast();
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [isEnabled, setIsEnabled] = useState(false);
  const [title, setTitle] = useState('Spin & Win');
  const [subtitle, setSubtitle] = useState('');
  const [maxSpins, setMaxSpins] = useState(3);
  const [slices, setSlices] = useState<SliceDraft[]>([]);
  const [entries, setEntries] = useState<AdminSpinWheelConfig['recent_entries']>([]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const cfg = await apiFetch<AdminSpinWheelConfig>('/api/v1/admin/spin-wheel');
      setIsEnabled(cfg.is_enabled);
      setTitle(cfg.title);
      setSubtitle(cfg.subtitle);
      setMaxSpins(cfg.max_spins_per_customer);
      setSlices(
        cfg.slices.map((s) => ({
          label: s.label,
          prize_type: s.prize_type,
          discount_percent: String(s.discount_percent || '0.00'),
          reward_note: s.reward_note || '',
          color_hex: s.color_hex,
          weight: s.weight,
        })),
      );
      setEntries(cfg.recent_entries || []);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to load spin wheel settings.', 'error');
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void load();
  }, [load]);

  const totalWeight = slices.reduce((sum, s) => sum + Math.max(1, Number(s.weight) || 1), 0) || 1;

  const addSlice = () => {
    if (slices.length >= 15) {
      showToast('Maximum of 15 slices allowed.', 'error');
      return;
    }
    setSlices((prev) => [
      ...prev,
      {
        label: '10% Off',
        prize_type: 'percent_off',
        discount_percent: '10.00',
        reward_note: '',
        color_hex: PALETTE[prev.length % PALETTE.length],
        weight: 10,
      },
    ]);
  };

  const removeSlice = (idx: number) => {
    if (slices.length <= 4) {
      showToast('Minimum of 4 slices required.', 'error');
      return;
    }
    setSlices((prev) => prev.filter((_, i) => i !== idx));
  };

  const updateSlice = (idx: number, patch: Partial<SliceDraft>) => {
    setSlices((prev) => prev.map((s, i) => (i === idx ? { ...s, ...patch } : s)));
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (slices.length < 4 || slices.length > 15) {
      showToast('Wheel must have between 4 and 15 slices.', 'error');
      return;
    }
    setSaving(true);
    try {
      const updated = await apiFetch<AdminSpinWheelConfig>('/api/v1/admin/spin-wheel', {
        method: 'PUT',
        body: JSON.stringify({
          is_enabled: isEnabled,
          title: title.trim(),
          subtitle: subtitle.trim(),
          max_spins_per_customer: Number(maxSpins),
          slices: slices.map((s) => ({
            label: s.label.trim(),
            prize_type: s.prize_type,
            discount_percent: Number(s.discount_percent || 0),
            reward_note: s.reward_note.trim() || null,
            color_hex: s.color_hex,
            weight: Math.max(1, Number(s.weight) || 1),
          })),
        }),
      });
      setEntries(updated.recent_entries || []);
      showToast(
        isEnabled ? 'Spin Wheel saved & LIVE on storefront!' : 'Spin Wheel saved (hidden from storefront).',
        'success',
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save Spin Wheel.', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <AdminLayout>
      <SEOHead title="Lucky Spin Wheel | Karnatik Admin" description="Configure the storefront spin wheel." canonicalPath="/admin/spin-wheel" noIndex />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold sm:text-3xl">
            <Gift className="h-6 w-6 text-[var(--accent-gold)]" aria-hidden="true" />
            Lucky Draw Spin Wheel
          </h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            When switched off, the wheel is completely hidden from the website. Configure 4 to 15 custom slices — every draw is decided securely on the server.
          </p>
        </div>
      </div>

      {loading ? (
        <p className="mt-6 text-sm text-[var(--text-muted)]">Loading Spin Wheel settings...</p>
      ) : (
        <form onSubmit={handleSave} className="mt-6 space-y-6">
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="card-surface space-y-4 p-5 text-xs lg:col-span-7">
              <label className="flex items-center gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/50 p-3.5 text-sm font-bold">
                <input
                  type="checkbox"
                  checked={isEnabled}
                  onChange={(e) => setIsEnabled(e.target.checked)}
                />
                Show Spin Wheel on storefront ({isEnabled ? 'ON — Live' : 'OFF — Completely Hidden'})
              </label>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="font-semibold">Wheel Heading</label>
                  <input required value={title} onChange={(e) => setTitle(e.target.value)} className="input-field mt-1" />
                </div>
                <div>
                  <label className="font-semibold">Spins Allowed Per Customer (1–10)</label>
                  <input
                    type="number"
                    min={1}
                    max={10}
                    value={maxSpins}
                    onChange={(e) => setMaxSpins(Number(e.target.value))}
                    className="input-field mt-1"
                  />
                </div>
              </div>
              <div>
                <label className="font-semibold">Subtitle</label>
                <input value={subtitle} onChange={(e) => setSubtitle(e.target.value)} className="input-field mt-1" />
              </div>

              <div className="flex items-center justify-between pt-2">
                <span className="font-bold uppercase tracking-wide text-[var(--text-muted)]">
                  Slices ({slices.length}/15 — min 4 required)
                </span>
                <button
                  type="button"
                  disabled={slices.length >= 15}
                  onClick={addSlice}
                  className="btn-secondary px-3 py-1.5 text-xs"
                >
                  <Plus className="h-3.5 w-3.5" /> Add Slice
                </button>
              </div>

              <div className="space-y-2.5">
                {slices.map((s, idx) => {
                  const pct = (((Math.max(1, Number(s.weight) || 1)) / totalWeight) * 100).toFixed(1);
                  return (
                    <div key={idx} className="grid items-end gap-2 rounded-xl border border-[var(--border-subtle)] p-2.5 sm:grid-cols-12">
                      <div className="sm:col-span-3">
                        <label className="text-[10px] font-semibold">Offer Label</label>
                        <input
                          required
                          value={s.label}
                          onChange={(e) => updateSlice(idx, { label: e.target.value })}
                          className="input-field mt-0.5 py-1.5 text-xs"
                        />
                      </div>
                      <div className="sm:col-span-3">
                        <label className="text-[10px] font-semibold">Type</label>
                        <select
                          value={s.prize_type}
                          onChange={(e) => updateSlice(idx, { prize_type: e.target.value as SpinPrizeType })}
                          className="input-field mt-0.5 py-1.5 text-xs"
                        >
                          <option value="percent_off">% Off</option>
                          <option value="free_item">Free Item</option>
                          <option value="better_luck">Better Luck</option>
                        </select>
                      </div>
                      <div className="sm:col-span-2">
                        <label className="text-[10px] font-semibold">{s.prize_type === 'percent_off' ? 'Off %' : 'Note'}</label>
                        {s.prize_type === 'percent_off' ? (
                          <input
                            type="number"
                            min={1}
                            max={90}
                            step="0.5"
                            value={s.discount_percent}
                            onChange={(e) => updateSlice(idx, { discount_percent: e.target.value })}
                            className="input-field mt-0.5 py-1.5 text-xs"
                          />
                        ) : (
                          <input
                            placeholder="Optional"
                            value={s.reward_note}
                            onChange={(e) => updateSlice(idx, { reward_note: e.target.value })}
                            className="input-field mt-0.5 py-1.5 text-xs"
                          />
                        )}
                      </div>
                      <div className="sm:col-span-2">
                        <label className="text-[10px] font-semibold">Chance ({pct}%)</label>
                        <input
                          type="number"
                          min={1}
                          max={1000}
                          value={s.weight}
                          onChange={(e) => updateSlice(idx, { weight: Number(e.target.value) })}
                          className="input-field mt-0.5 py-1.5 text-xs"
                        />
                      </div>
                      <div className="flex items-center justify-end gap-1.5 sm:col-span-2">
                        <input
                          type="color"
                          value={s.color_hex}
                          onChange={(e) => updateSlice(idx, { color_hex: e.target.value })}
                          className="h-8 w-8 cursor-pointer rounded border border-[var(--border-subtle)] bg-transparent p-0.5"
                        />
                        <button
                          type="button"
                          disabled={slices.length <= 4}
                          onClick={() => removeSlice(idx)}
                          aria-label={`Remove slice ${idx + 1}`}
                          className="rounded-lg border border-red-200 p-1.5 text-[var(--status-danger)] disabled:opacity-30"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>

              <button type="submit" disabled={saving} className="btn-primary">
                <Save className="h-4 w-4" />
                {saving ? 'Saving...' : 'Save Spin Wheel Settings'}
              </button>
            </div>

            <div className="card-surface flex flex-col items-center justify-start gap-4 p-5 lg:col-span-5">
              <p className="text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">Live Preview</p>
              <SpinWheelSvg slices={slices} rotationDeg={0} size={260} />
              <p className="text-center text-xs text-[var(--text-muted)]">
                Prizes save directly to each customer&apos;s account — zero public coupon codes are ever shown.
              </p>
            </div>
          </div>

          {/* Recent Spins Log */}
          <div className="card-surface overflow-x-auto p-5">
            <h2 className="text-lg font-bold">Recent Customer Spins</h2>
            {entries.length === 0 ? (
              <p className="mt-2 text-xs text-[var(--text-muted)]">No spins recorded yet.</p>
            ) : (
              <table className="mt-3 w-full text-left text-xs">
                <thead className="border-b border-[var(--border-subtle)] text-[11px] uppercase text-[var(--text-muted)]">
                  <tr>
                    <th className="py-2 pr-3">Customer</th>
                    <th className="py-2 pr-3">Prize</th>
                    <th className="py-2 pr-3">Date</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {entries.map((e) => (
                    <tr key={e.id}>
                      <td className="py-2 pr-3">{e.customer_email}</td>
                      <td className="py-2 pr-3 font-semibold">{e.prize_label}</td>
                      <td className="py-2 pr-3 text-[var(--text-muted)]">
                        {new Date(e.created_at).toLocaleString('en-IN')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </form>
      )}
    </AdminLayout>
  );
}
