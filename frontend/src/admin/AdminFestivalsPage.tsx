import React, { useCallback, useEffect, useState } from 'react';
import { Helmet } from 'react-helmet-async';
import { Calendar, Edit3, Plus, Search, Sparkles, Trash2, X } from 'lucide-react';
import { apiFetch } from '../api/client';
import { FestivalCornerArt } from '../components/FestivalCornerArt';
import { useToast } from '../context/ToastContext';
import type {
  AdminFestivalTheme,
  FestivalCornerArtType,
  FestivalEffectIntensity,
  FestivalEffectType,
} from '../types';
import { AdminLayout } from './AdminLayout';

const EFFECT_OPTIONS: Array<{ value: FestivalEffectType; label: string }> = [
  { value: 'none', label: 'None (colours & banner only)' },
  { value: 'snow', label: 'Falling Snow (Christmas / Winter)' },
  { value: 'diyas_sparkles', label: 'Lamps, Sparkles & Stars (Deepavali / Karthika)' },
  { value: 'sugarcane_kolam', label: 'Sugarcane & Kolam Sparkles (Pongal)' },
  { value: 'kites', label: 'Drifting Kites (Sankranti)' },
  { value: 'colors_holi', label: 'Floating Colour Puffs (Holi)' },
  { value: 'petals', label: 'Drifting Flower Petals' },
  { value: 'tricolor', label: 'Tricolor Ribbons (National Days)' },
  { value: 'crescents_stars', label: 'Crescents & Twinkling Stars (Eid / Ramzan)' },
  { value: 'lanterns', label: 'Rising Warm Lanterns' },
];

const CORNER_ART_OPTIONS: Array<{ value: FestivalCornerArtType; label: string }> = [
  { value: 'none', label: 'None' },
  { value: 'holly', label: 'Holly & Berries' },
  { value: 'diya', label: 'Diya Lamp' },
  { value: 'kolam', label: 'Kolam Pattern' },
  { value: 'sugarcane', label: 'Sugarcane Stalk' },
  { value: 'tricolor_ribbon', label: 'Tricolor Ribbon' },
  { value: 'marigold', label: 'Marigold Flower' },
  { value: 'crescent', label: 'Crescent & Star' },
  { value: 'lotus', label: 'Lotus Blossom' },
  { value: 'bell', label: 'Temple Bell' },
];

interface FormState {
  id: string | null;
  name: string;
  slug: string;
  greeting_text: string;
  starts_at: string;
  ends_at: string;
  is_active: boolean;
  priority: number;
  primary_color: string;
  accent_color: string;
  surface_tint: string;
  banner_bg_color: string;
  banner_text_color: string;
  effect_type: FestivalEffectType;
  effect_intensity: FestivalEffectIntensity;
  snow_pile_enabled: boolean;
  corner_art: FestivalCornerArtType;
  offer_label: string;
  offer_link: string;
  banner_image_path: string | null;
  remove_banner_image: boolean;
}

const EMPTY_FORM: FormState = {
  id: null,
  name: '',
  slug: '',
  greeting_text: '',
  starts_at: '',
  ends_at: '',
  is_active: false,
  priority: 10,
  primary_color: '#183D27',
  accent_color: '#C6A65B',
  surface_tint: '#F8F5EB',
  banner_bg_color: '#183D27',
  banner_text_color: '#FFFDF6',
  effect_type: 'petals',
  effect_intensity: 'medium',
  snow_pile_enabled: false,
  corner_art: 'none',
  offer_label: '',
  offer_link: '/shop',
  banner_image_path: null,
  remove_banner_image: false,
};

function toLocalDatetimeInput(iso: string | null): string {
  if (!iso) return '';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return '';
  const offset = dt.getTimezoneOffset() * 60000;
  return new Date(dt.getTime() - offset).toISOString().slice(0, 16);
}

function toIsoOrNull(localVal: string): string | null {
  if (!localVal.trim()) return null;
  const dt = new Date(localVal);
  return Number.isNaN(dt.getTime()) ? null : dt.toISOString();
}

export function AdminFestivalsPage() {
  const { showToast } = useToast();
  const [festivals, setFestivals] = useState<AdminFestivalTheme[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [bannerFile, setBannerFile] = useState<File | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<AdminFestivalTheme | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const rows = await apiFetch<AdminFestivalTheme[]>('/api/v1/admin/festivals');
      setFestivals(Array.isArray(rows) ? rows : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load festival themes.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const openCreate = () => {
    setForm(EMPTY_FORM);
    setBannerFile(null);
    setDrawerOpen(true);
  };

  const openEdit = (fest: AdminFestivalTheme) => {
    setForm({
      id: fest.id,
      name: fest.name,
      slug: fest.slug,
      greeting_text: fest.greeting_text,
      starts_at: toLocalDatetimeInput(fest.starts_at),
      ends_at: toLocalDatetimeInput(fest.ends_at),
      is_active: fest.is_active,
      priority: fest.priority,
      primary_color: fest.primary_color,
      accent_color: fest.accent_color,
      surface_tint: fest.surface_tint,
      banner_bg_color: fest.banner_bg_color,
      banner_text_color: fest.banner_text_color,
      effect_type: fest.effect_type,
      effect_intensity: fest.effect_intensity,
      snow_pile_enabled: fest.snow_pile_enabled,
      corner_art: fest.corner_art,
      offer_label: fest.offer_label || '',
      offer_link: fest.offer_link || '',
      banner_image_path: fest.banner_image_path,
      remove_banner_image: false,
    });
    setBannerFile(null);
    setDrawerOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        name: form.name.trim(),
        ...(form.id ? {} : { slug: form.slug.trim() || undefined }),
        greeting_text: form.greeting_text.trim(),
        starts_at: toIsoOrNull(form.starts_at),
        ends_at: toIsoOrNull(form.ends_at),
        is_active: form.is_active,
        priority: Number(form.priority) || 0,
        primary_color: form.primary_color,
        accent_color: form.accent_color,
        surface_tint: form.surface_tint,
        banner_bg_color: form.banner_bg_color,
        banner_text_color: form.banner_text_color,
        effect_type: form.effect_type,
        effect_intensity: form.effect_intensity,
        snow_pile_enabled: form.snow_pile_enabled,
        corner_art: form.corner_art,
        offer_label: form.offer_label.trim() || null,
        offer_link: form.offer_link.trim() || null,
        ...(form.id ? { remove_banner_image: form.remove_banner_image } : {}),
      };
      const fd = new FormData();
      fd.append('payload', JSON.stringify(payload));
      if (bannerFile) fd.append('banner_image', bannerFile);

      if (form.id) {
        await apiFetch<AdminFestivalTheme>(`/api/v1/admin/festivals/${form.id}`, {
          method: 'PATCH',
          body: fd,
        });
        showToast('Festival theme updated.', 'success');
      } else {
        await apiFetch<AdminFestivalTheme>('/api/v1/admin/festivals', {
          method: 'POST',
          body: fd,
        });
        showToast('Festival theme created.', 'success');
      }
      setDrawerOpen(false);
      await load();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save festival theme.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleToggle = async (fest: AdminFestivalTheme) => {
    try {
      await apiFetch<AdminFestivalTheme>(`/api/v1/admin/festivals/${fest.id}/toggle`, {
        method: 'POST',
      });
      showToast(`${fest.name} ${fest.is_active ? 'switched off' : 'switched on'}.`, 'success');
      await load();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to toggle festival.', 'error');
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await apiFetch(`/api/v1/admin/festivals/${deleteTarget.id}`, { method: 'DELETE' });
      showToast(`Deleted ${deleteTarget.name}.`, 'info');
      setDeleteTarget(null);
      await load();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to delete festival.', 'error');
    }
  };

  const filtered = festivals.filter(
    (f) =>
      f.name.toLowerCase().includes(search.trim().toLowerCase()) ||
      f.slug.toLowerCase().includes(search.trim().toLowerCase()) ||
      f.effect_type.toLowerCase().includes(search.trim().toLowerCase()),
  );

  const liveFestival = festivals.find((f) => f.is_live_now);

  return (
    <AdminLayout>
      <Helmet>
        <title>Festival Themes | Karnatik Admin</title>
      </Helmet>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold sm:text-3xl">
            <Sparkles className="h-6 w-6 text-[var(--accent-gold)]" aria-hidden="true" />
            Festival Themes
          </h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            Schedule seasonal greetings, colours, corner artwork, and lightweight canvas effects.
            The storefront switches automatically during the scheduled dates and returns to normal afterwards.
          </p>
        </div>
        <button type="button" onClick={openCreate} className="btn-primary text-xs">
          <Plus className="h-4 w-4" aria-hidden="true" />
          Add Custom Festival
        </button>
      </div>

      {liveFestival && (
        <div className="mt-4 rounded-xl border border-emerald-300 bg-emerald-50/80 px-4 py-3 text-xs text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-100">
          <strong>Live on storefront right now:</strong> {liveFestival.name} ({liveFestival.effect_type.replace('_', ' ')})
        </div>
      )}

      <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
        <div className="relative w-full max-w-xs">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search 24+ festivals..."
            className="input-field py-2 pl-9 text-xs"
          />
        </div>
        <span className="text-xs text-[var(--text-muted)]">
          Showing {filtered.length} of {festivals.length} themes
        </span>
      </div>

      {error && (
        <div className="card-surface mt-4 border-red-200 bg-red-50/70 p-4 text-xs text-[var(--status-danger)] dark:border-red-900/50 dark:bg-red-950/30">
          {error}
        </div>
      )}

      {loading ? (
        <p className="mt-6 text-sm text-[var(--text-muted)]">Loading festival themes...</p>
      ) : (
        <div className="card-surface mt-5 overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-xs">
            <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)]/50 text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
              <tr>
                <th className="px-4 py-3">Festival</th>
                <th className="px-4 py-3">Colours</th>
                <th className="px-4 py-3">Effect</th>
                <th className="px-4 py-3">Schedule</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {filtered.map((fest) => (
                <tr key={fest.id} className="hover:bg-[var(--bg-subtle)]/30">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2.5">
                      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[var(--bg-subtle)]">
                        {fest.corner_art !== 'none' ? (
                          <FestivalCornerArt
                            art={fest.corner_art}
                            primaryColor={fest.primary_color}
                            accentColor={fest.accent_color}
                          />
                        ) : (
                          <Sparkles className="h-4 w-4 text-[var(--text-muted)]" />
                        )}
                      </span>
                      <div>
                        <p className="font-bold text-[var(--text-primary)]">{fest.name}</p>
                        <p className="max-w-[240px] truncate text-[11px] text-[var(--text-muted)]">
                          {fest.greeting_text || '—'}
                        </p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-1">
                      <span
                        title={`Primary ${fest.primary_color}`}
                        style={{ backgroundColor: fest.primary_color }}
                        className="h-4 w-4 rounded-full border border-black/15"
                      />
                      <span
                        title={`Accent ${fest.accent_color}`}
                        style={{ backgroundColor: fest.accent_color }}
                        className="h-4 w-4 rounded-full border border-black/15"
                      />
                      <span
                        title={`Banner ${fest.banner_bg_color}`}
                        style={{ backgroundColor: fest.banner_bg_color }}
                        className="h-4 w-4 rounded-full border border-black/15"
                      />
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <span className="rounded-full bg-[var(--bg-subtle)] px-2 py-0.5 font-semibold">
                      {fest.effect_type.replace('_', ' ')}
                    </span>
                    {fest.snow_pile_enabled && (
                      <span className="ml-1 rounded-full bg-sky-100 px-2 py-0.5 text-[10px] font-bold text-sky-900 dark:bg-sky-950 dark:text-sky-200">
                        Snow pile
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-[var(--text-muted)]">
                    {fest.starts_at || fest.ends_at ? (
                      <div className="flex items-center gap-1">
                        <Calendar className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span>
                          {fest.starts_at ? new Date(fest.starts_at).toLocaleDateString('en-IN') : 'Any'}
                          {' → '}
                          {fest.ends_at ? new Date(fest.ends_at).toLocaleDateString('en-IN') : 'Open'}
                        </span>
                      </div>
                    ) : (
                      <span>Manual (always on when active)</span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <button
                      type="button"
                      onClick={() => void handleToggle(fest)}
                      className={`rounded-full px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide ${
                        fest.is_live_now
                          ? 'bg-emerald-600 text-white'
                          : fest.is_active
                            ? 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200'
                            : 'bg-[var(--bg-subtle)] text-[var(--text-muted)]'
                      }`}
                    >
                      {fest.is_live_now ? 'Live' : fest.is_active ? 'Scheduled' : 'Off'}
                    </button>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => openEdit(fest)}
                        aria-label={`Edit ${fest.name}`}
                        className="rounded-lg border border-[var(--border-subtle)] p-1.5 hover:bg-[var(--bg-subtle)]"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => setDeleteTarget(fest)}
                        aria-label={`Delete ${fest.name}`}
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
        </div>
      )}

      {/* Create / Edit Drawer */}
      {drawerOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={form.id ? `Edit ${form.name}` : 'Create Festival Theme'}
          className="fixed inset-0 z-50 flex justify-end bg-black/50"
        >
          <div className="flex h-full w-full max-w-xl flex-col bg-[var(--bg-surface)] shadow-2xl">
            <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-5 py-4">
              <h2 className="text-xl font-bold">
                {form.id ? `Edit ${form.name}` : 'Add Custom Festival Theme'}
              </h2>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                aria-label="Close drawer"
                className="rounded-lg border border-[var(--border-subtle)] p-1.5"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSave} className="flex-1 space-y-4 overflow-y-auto p-5 text-xs">
              {/* Live Mini Preview */}
              <div
                style={{
                  backgroundColor: form.banner_bg_color,
                  color: form.banner_text_color,
                }}
                className="relative flex items-center justify-between gap-2 overflow-hidden rounded-xl px-4 py-3 shadow-xs"
              >
                <div className="flex items-center gap-2">
                  {form.corner_art !== 'none' && (
                    <span className="h-9 w-9 shrink-0">
                      <FestivalCornerArt
                        art={form.corner_art}
                        primaryColor={form.primary_color}
                        accentColor={form.accent_color}
                      />
                    </span>
                  )}
                  <div>
                    <p className="text-[10px] font-bold uppercase opacity-75">Live Preview</p>
                    <p className="font-semibold">
                      {form.name || 'Festival Name'}: {form.greeting_text || 'Your festive greeting...'}
                    </p>
                  </div>
                </div>
                {form.offer_label && (
                  <span
                    style={{ backgroundColor: form.accent_color, color: '#111914' }}
                    className="shrink-0 rounded-full px-3 py-1 text-[10px] font-bold"
                  >
                    {form.offer_label}
                  </span>
                )}
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block font-semibold">Festival Name</label>
                  <input
                    required
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    className="input-field mt-1"
                  />
                </div>
                <div>
                  <label className="block font-semibold">Priority (higher wins overlap)</label>
                  <input
                    type="number"
                    min={0}
                    max={100}
                    value={form.priority}
                    onChange={(e) => setForm({ ...form, priority: Number(e.target.value) })}
                    className="input-field mt-1"
                  />
                </div>
              </div>

              <div>
                <label className="block font-semibold">Greeting Text</label>
                <input
                  maxLength={240}
                  value={form.greeting_text}
                  onChange={(e) => setForm({ ...form, greeting_text: e.target.value })}
                  placeholder="Happy Deepavali! May lamps and natural radiance fill your home."
                  className="input-field mt-1"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block font-semibold">Start Date (optional)</label>
                  <input
                    type="datetime-local"
                    value={form.starts_at}
                    onChange={(e) => setForm({ ...form, starts_at: e.target.value })}
                    className="input-field mt-1"
                  />
                </div>
                <div>
                  <label className="block font-semibold">End Date (optional)</label>
                  <input
                    type="datetime-local"
                    value={form.ends_at}
                    onChange={(e) => setForm({ ...form, ends_at: e.target.value })}
                    className="input-field mt-1"
                  />
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block font-semibold">Falling / Floating Effect</label>
                  <select
                    value={form.effect_type}
                    onChange={(e) =>
                      setForm({ ...form, effect_type: e.target.value as FestivalEffectType })
                    }
                    className="input-field mt-1"
                  >
                    {EFFECT_OPTIONS.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold">Effect Intensity</label>
                  <select
                    value={form.effect_intensity}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        effect_intensity: e.target.value as FestivalEffectIntensity,
                      })
                    }
                    className="input-field mt-1"
                  >
                    <option value="low">Low (extra light)</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                  </select>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block font-semibold">Corner Decoration</label>
                  <select
                    value={form.corner_art}
                    onChange={(e) =>
                      setForm({ ...form, corner_art: e.target.value as FestivalCornerArtType })
                    }
                    className="input-field mt-1"
                  >
                    {CORNER_ART_OPTIONS.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex flex-col justify-end gap-2 pb-1">
                  <label className="flex items-center gap-2 font-semibold">
                    <input
                      type="checkbox"
                      checked={form.is_active}
                      onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
                    />
                    Active (switch on within schedule)
                  </label>
                  <label className="flex items-center gap-2 font-semibold">
                    <input
                      type="checkbox"
                      checked={form.snow_pile_enabled}
                      onChange={(e) => setForm({ ...form, snow_pile_enabled: e.target.checked })}
                    />
                    Snow pile on header &amp; cards
                  </label>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                {(
                  [
                    ['primary_color', 'Primary'],
                    ['accent_color', 'Accent'],
                    ['surface_tint', 'Surface'],
                    ['banner_bg_color', 'Banner BG'],
                    ['banner_text_color', 'Banner Text'],
                  ] as const
                ).map(([key, label]) => (
                  <label key={key} className="block font-semibold">
                    {label}
                    <input
                      type="color"
                      value={form[key]}
                      onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                      className="mt-1 h-9 w-full cursor-pointer rounded border border-[var(--border-subtle)] bg-transparent p-0.5"
                    />
                  </label>
                ))}
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block font-semibold">Offer Button Label (optional)</label>
                  <input
                    maxLength={80}
                    value={form.offer_label}
                    onChange={(e) => setForm({ ...form, offer_label: e.target.value })}
                    placeholder="Explore Festive Gifts"
                    className="input-field mt-1"
                  />
                </div>
                <div>
                  <label className="block font-semibold">Offer Link (optional)</label>
                  <input
                    maxLength={500}
                    value={form.offer_link}
                    onChange={(e) => setForm({ ...form, offer_link: e.target.value })}
                    placeholder="/shop"
                    className="input-field mt-1"
                  />
                </div>
              </div>

              <div>
                <label className="block font-semibold">
                  Optional Banner Backdrop Image (JPG, PNG, WebP, HEIC → WebP)
                </label>
                <input
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp,.heic,.heif,image/jpeg,image/png,image/webp,image/heic,image/heif"
                  onChange={(e) => setBannerFile(e.target.files?.[0] || null)}
                  className="input-field mt-1 py-1.5"
                />
                {form.banner_image_path && !form.remove_banner_image && (
                  <div className="mt-2 flex items-center gap-3">
                    <img
                      src={form.banner_image_path}
                      alt="Current banner backdrop"
                      className="h-12 w-24 rounded object-cover"
                    />
                    <button
                      type="button"
                      onClick={() => setForm({ ...form, remove_banner_image: true })}
                      className="text-[var(--status-danger)] underline"
                    >
                      Remove image
                    </button>
                  </div>
                )}
              </div>

              <div className="flex justify-end gap-2 border-t border-[var(--border-subtle)] pt-4">
                <button
                  type="button"
                  onClick={() => setDrawerOpen(false)}
                  className="btn-secondary text-xs"
                >
                  Cancel
                </button>
                <button type="submit" disabled={saving} className="btn-primary text-xs">
                  {saving ? 'Saving...' : form.id ? 'Save Changes' : 'Create Festival'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation */}
      {deleteTarget && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
        >
          <div className="card-surface w-full max-w-sm p-6 text-sm">
            <h3 className="text-lg font-bold">Delete {deleteTarget.name}?</h3>
            <p className="mt-2 text-xs text-[var(--text-muted)]">
              This removes the festival theme and any uploaded backdrop image from disk.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="btn-secondary text-xs"
              >
                Cancel
              </button>
              <button type="button" onClick={() => void handleDelete()} className="btn-danger text-xs">
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </AdminLayout>
  );
}
