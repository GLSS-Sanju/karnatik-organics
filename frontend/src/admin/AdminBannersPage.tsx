import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowDown,
  ArrowUp,
  Edit3,
  Eye,
  Plus,
  RefreshCw,
  Trash2,
  X,
} from 'lucide-react';
import { apiFetch } from '../api/client';
import { ConfirmModal } from '../components/ConfirmModal';
import { HeroBannerSlider } from '../components/HeroBannerSlider';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useToast } from '../context/ToastContext';
import type { HomeBannerItem, HomepageSettings } from '../types';
import { AdminLayout } from './AdminLayout';

function toInputDateTime(iso: string | null | undefined): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function AdminBannersPage() {
  const { hasPermission } = useAdminAuth();
  const { showToast } = useToast();
  const canManage = hasPermission('homepage.manage');

  const [banners, setBanners] = useState<HomeBannerItem[]>([]);
  const [settings, setSettings] = useState<HomepageSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const [showPreview, setShowPreview] = useState(false);

  // Drawer form state
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editing, setEditing] = useState<HomeBannerItem | null>(null);
  const [title, setTitle] = useState('');
  const [heading, setHeading] = useState('');
  const [subtext, setSubtext] = useState('');
  const [buttonLabel, setButtonLabel] = useState('');
  const [buttonLink, setButtonLink] = useState('');
  const [altText, setAltText] = useState('');
  const [startsAt, setStartsAt] = useState('');
  const [endsAt, setEndsAt] = useState('');
  const [isActive, setIsActive] = useState(true);
  const [desktopFile, setDesktopFile] = useState<File | null>(null);
  const [mobileFile, setMobileFile] = useState<File | null>(null);
  const [drawerError, setDrawerError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<HomeBannerItem | null>(null);

  const getScheduleState = (b: HomeBannerItem): { label: string; cls: string } => {
    if (!b.is_active) {
      return {
        label: 'Hidden (inactive)',
        cls: 'text-[var(--text-muted)]',
      };
    }
    const now = Date.now();
    if (b.starts_at && new Date(b.starts_at).getTime() > now) {
      return {
        label: `Scheduled (starts ${new Date(b.starts_at).toLocaleString('en-IN')})`,
        cls: 'text-amber-700 dark:text-amber-300',
      };
    }
    if (b.ends_at && new Date(b.ends_at).getTime() < now) {
      return {
        label: 'Expired',
        cls: 'text-[var(--status-danger)]',
      };
    }
    return {
      label: 'Live on Home Page',
      cls: 'text-emerald-700 dark:text-emerald-400',
    };
  };

  const loadAll = useCallback(async () => {
    if (!canManage) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [list, cfg] = await Promise.all([
        apiFetch<HomeBannerItem[]>('/api/v1/admin/home-banners'),
        apiFetch<HomepageSettings>('/api/v1/admin/homepage-settings'),
      ]);
      setBanners(Array.isArray(list) ? list : []);
      setSettings(cfg);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load banners.');
    } finally {
      setLoading(false);
    }
  }, [canManage]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const openCreate = () => {
    setEditing(null);
    setTitle('');
    setHeading('');
    setSubtext('');
    setButtonLabel('');
    setButtonLink('');
    setAltText('');
    setStartsAt('');
    setEndsAt('');
    setIsActive(true);
    setDesktopFile(null);
    setMobileFile(null);
    setDrawerError(null);
    setDrawerOpen(true);
  };

  const openEdit = (b: HomeBannerItem) => {
    setEditing(b);
    setTitle(b.title || '');
    setHeading(b.heading || '');
    setSubtext(b.subtext || '');
    setButtonLabel(b.button_label || '');
    setButtonLink(b.button_link || '');
    setAltText(b.alt_text || '');
    setStartsAt(toInputDateTime(b.starts_at));
    setEndsAt(toInputDateTime(b.ends_at));
    setIsActive(Boolean(b.is_active));
    setDesktopFile(null);
    setMobileFile(null);
    setDrawerError(null);
    setDrawerOpen(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setDrawerError(null);
    if (!editing && !desktopFile) {
      const msg = 'Please select a desktop banner image (JPG, PNG, WebP, or HEIC).';
      setDrawerError(msg);
      showToast(msg, 'error');
      return;
    }
    const maxBytes = 15 * 1024 * 1024;
    if (desktopFile && desktopFile.size > maxBytes) {
      const msg = `Desktop image is too large (${(desktopFile.size / (1024 * 1024)).toFixed(1)} MB). Maximum is 15 MB.`;
      setDrawerError(msg);
      showToast(msg, 'error');
      return;
    }
    if (mobileFile && mobileFile.size > maxBytes) {
      const msg = `Mobile image is too large (${(mobileFile.size / (1024 * 1024)).toFixed(1)} MB). Maximum is 15 MB.`;
      setDrawerError(msg);
      showToast(msg, 'error');
      return;
    }
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append('title', title);
      fd.append('heading', heading);
      fd.append('subtext', subtext);
      fd.append('button_label', buttonLabel);
      fd.append('button_link', buttonLink);
      fd.append('alt_text', altText);
      fd.append('is_active', String(isActive));
      fd.append('starts_at', startsAt ? new Date(startsAt).toISOString() : '');
      fd.append('ends_at', endsAt ? new Date(endsAt).toISOString() : '');
      if (desktopFile) fd.append('desktop_image', desktopFile);
      if (mobileFile) fd.append('mobile_image', mobileFile);

      if (editing) {
        await apiFetch(`/api/v1/admin/home-banners/${editing.id}`, {
          method: 'PATCH',
          body: fd,
        });
        showToast('Banner updated.', 'success');
      } else {
        await apiFetch('/api/v1/admin/home-banners', {
          method: 'POST',
          body: fd,
        });
        showToast('Banner created & converted to WebP.', 'success');
      }
      setDrawerOpen(false);
      await loadAll();
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Unable to save banner. Please check image format and size.';
      setDrawerError(msg);
      showToast(msg, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggle = async (b: HomeBannerItem) => {
    try {
      const updated = await apiFetch<HomeBannerItem>(`/api/v1/admin/home-banners/${b.id}/toggle`, {
        method: 'POST',
        body: JSON.stringify({ is_active: !b.is_active }),
      });
      setBanners((prev) => prev.map((x) => (x.id === b.id ? updated : x)));
      showToast(`Banner ${updated.is_active ? 'activated' : 'hidden'}.`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to toggle banner.', 'error');
    }
  };

  const handleMove = async (index: number, delta: -1 | 1) => {
    const nextIdx = index + delta;
    if (nextIdx < 0 || nextIdx >= banners.length) return;
    const reordered = [...banners];
    const [moved] = reordered.splice(index, 1);
    reordered.splice(nextIdx, 0, moved);
    setBanners(reordered);
    try {
      const saved = await apiFetch<HomeBannerItem[]>('/api/v1/admin/home-banners/reorder', {
        method: 'POST',
        body: JSON.stringify({ item_ids: reordered.map((x) => x.id) }),
      });
      setBanners(saved);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to reorder banners.', 'error');
      await loadAll();
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await apiFetch(`/api/v1/admin/home-banners/${deleteTarget.id}`, { method: 'DELETE' });
      showToast('Banner deleted.', 'info');
      setDeleteTarget(null);
      await loadAll();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to delete banner.', 'error');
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
          home_banners_enabled: settings.home_banners_enabled,
          home_banner_autoplay_seconds: Number(settings.home_banner_autoplay_seconds),
          home_banner_show_arrows: settings.home_banner_show_arrows,
          home_banner_show_dots: settings.home_banner_show_dots,
        }),
      });
      setSettings(updated);
      showToast('Slider settings saved.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save settings.', 'error');
    } finally {
      setSavingSettings(false);
    }
  };

  return (
    <AdminLayout>
      <SEOHead
        title="Admin — Homepage Banners"
        description="Manage homepage banner slider slides, schedules, and autoplay settings."
        canonicalPath="/admin/banners"
        noIndex
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold">Homepage Banner Slider</h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Upload JPG, PNG, WebP, or HEIC images (recommended <strong>min 3, max 9</strong> banners) — converted automatically to desktop &amp; mobile WebP.
          </p>
        </div>
        {canManage && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setShowPreview((p) => !p)}
              className="btn-secondary px-4 py-2 text-xs"
            >
              <Eye className="h-3.5 w-3.5" aria-hidden="true" />
              {showPreview ? 'Hide Preview' : 'Live Preview'}
            </button>
            <button
              type="button"
              onClick={openCreate}
              disabled={banners.length >= 9}
              className="btn-primary px-4 py-2 text-xs"
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Add Banner ({banners.length}/9)
            </button>
          </div>
        )}
      </div>

      {!canManage ? (
        <div className="card-surface mt-6 p-6 text-sm text-[var(--text-muted)]">
          You do not have permission (`homepage.manage`) to manage homepage banners.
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
          {banners.filter((b) => b.is_active).length < 3 && (
            <div className="rounded-xl border border-amber-300 bg-amber-50/80 px-4 py-3 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100">
              <strong>Recommended minimum: 3 active banners</strong> (currently{' '}
              {banners.filter((b) => b.is_active).length} active, max 9). Add or activate more banners for a smooth top slider rotation.
            </div>
          )}
          {/* Live preview */}
          {showPreview && settings && (
            <div className="card-surface overflow-hidden">
              <div className="border-b border-[var(--border-subtle)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">
                Live Storefront Preview (active banners)
              </div>
              <HeroBannerSlider
                data={{
                  enabled: true,
                  autoplay_seconds: settings.home_banner_autoplay_seconds,
                  show_arrows: settings.home_banner_show_arrows,
                  show_dots: settings.home_banner_show_dots,
                  items: banners.filter((b) => b.is_active),
                }}
              />
              {banners.filter((b) => b.is_active).length === 0 && (
                <p className="p-6 text-center text-xs text-[var(--text-muted)]">
                  No active banners to preview.
                </p>
              )}
            </div>
          )}

          {/* Slider settings card */}
          {settings && (
            <form onSubmit={handleSaveSettings} className="card-surface p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-bold">Slider Settings</h2>
                <Link to="/admin/settings" className="text-xs font-semibold text-[var(--brand-primary)] hover:underline">
                  All Homepage Sections →
                </Link>
              </div>
              <div className="mt-4 flex flex-wrap items-end gap-5 text-xs">
                <label className="flex items-center gap-2 font-semibold">
                  <input
                    type="checkbox"
                    checked={settings.home_banners_enabled}
                    onChange={(e) =>
                      setSettings({ ...settings, home_banners_enabled: e.target.checked })
                    }
                    className="h-4 w-4 accent-[var(--brand-primary)]"
                  />
                  Section Enabled
                </label>
                <label className="flex items-center gap-2 font-semibold">
                  <input
                    type="checkbox"
                    checked={settings.home_banner_show_arrows}
                    onChange={(e) =>
                      setSettings({ ...settings, home_banner_show_arrows: e.target.checked })
                    }
                    className="h-4 w-4 accent-[var(--brand-primary)]"
                  />
                  Show Arrows
                </label>
                <label className="flex items-center gap-2 font-semibold">
                  <input
                    type="checkbox"
                    checked={settings.home_banner_show_dots}
                    onChange={(e) =>
                      setSettings({ ...settings, home_banner_show_dots: e.target.checked })
                    }
                    className="h-4 w-4 accent-[var(--brand-primary)]"
                  />
                  Show Dots
                </label>
                <div>
                  <label className="block font-semibold">Autoplay (seconds)</label>
                  <input
                    type="number"
                    min={2}
                    max={30}
                    value={settings.home_banner_autoplay_seconds}
                    onChange={(e) =>
                      setSettings({
                        ...settings,
                        home_banner_autoplay_seconds: Number(e.target.value),
                      })
                    }
                    className="input-field mt-1 w-24 py-1.5"
                  />
                </div>
                <button type="submit" disabled={savingSettings} className="btn-primary px-4 py-2 text-xs">
                  {savingSettings ? 'Saving...' : 'Save Settings'}
                </button>
              </div>
            </form>
          )}

          {/* Banners Table */}
          <div className="card-surface overflow-x-auto">
            {banners.length === 0 ? (
              <div className="p-10 text-center text-sm text-[var(--text-muted)]">
                No banners added yet. Click <strong>Add Banner</strong> to upload your first hero slide.
              </div>
            ) : (
              <table className="w-full min-w-[680px] text-left text-xs">
                <thead className="border-b border-[var(--border-subtle)] uppercase text-[var(--text-muted)]">
                  <tr>
                    <th className="px-4 py-3">Order</th>
                    <th className="px-4 py-3">Preview</th>
                    <th className="px-4 py-3">Title &amp; Text</th>
                    <th className="px-4 py-3">Schedule</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {banners.map((b, idx) => (
                    <tr key={b.id}>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-1">
                          <span className="w-5 font-bold">{idx + 1}</span>
                          <button
                            type="button"
                            disabled={idx === 0}
                            onClick={() => void handleMove(idx, -1)}
                            aria-label="Move banner up"
                            className="rounded border border-[var(--border-subtle)] p-1 disabled:opacity-30"
                          >
                            <ArrowUp className="h-3 w-3" />
                          </button>
                          <button
                            type="button"
                            disabled={idx === banners.length - 1}
                            onClick={() => void handleMove(idx, 1)}
                            aria-label="Move banner down"
                            className="rounded border border-[var(--border-subtle)] p-1 disabled:opacity-30"
                          >
                            <ArrowDown className="h-3 w-3" />
                          </button>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <img
                          src={b.desktop_image_path}
                          alt={b.alt_text || b.title}
                          className="h-12 w-24 rounded-lg border border-[var(--border-subtle)] object-cover"
                        />
                      </td>
                      <td className="px-4 py-3">
                        <p className="font-bold text-[var(--text-primary)]">{b.title}</p>
                        {b.heading && <p className="text-[var(--text-muted)]">{b.heading}</p>}
                        {b.button_link && (
                          <p className="mt-0.5 font-mono text-[10px] text-[var(--text-muted)]">
                            {b.button_label || 'Link'} → {b.button_link}
                          </p>
                        )}
                      </td>
                      <td className="px-4 py-3 text-[var(--text-muted)]">
                        {b.starts_at || b.ends_at ? (
                          <div className="space-y-0.5">
                            {b.starts_at && <p>From: {new Date(b.starts_at).toLocaleDateString('en-IN')}</p>}
                            {b.ends_at && <p>To: {new Date(b.ends_at).toLocaleDateString('en-IN')}</p>}
                          </div>
                        ) : (
                          'Always'
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <button
                          type="button"
                          onClick={() => void handleToggle(b)}
                          className={`rounded-full px-2.5 py-1 text-[11px] font-bold ${
                            b.is_active
                              ? 'bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200'
                              : 'bg-[var(--bg-subtle)] text-[var(--text-muted)]'
                          }`}
                        >
                          {b.is_active ? 'Active' : 'Hidden'}
                        </button>
                        <p className={`mt-1 text-[10px] font-semibold ${getScheduleState(b).cls}`}>
                          {getScheduleState(b).label}
                        </p>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => openEdit(b)}
                            aria-label={`Edit ${b.title}`}
                            className="rounded-lg border border-[var(--border-subtle)] p-1.5 hover:bg-[var(--bg-subtle)]"
                          >
                            <Edit3 className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setDeleteTarget(b)}
                            aria-label={`Delete ${b.title}`}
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

      {/* Slide-over Create / Edit Drawer */}
      {drawerOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={editing ? 'Edit banner' : 'Add banner'}
          className="fixed inset-0 z-50 flex justify-end bg-black/50 backdrop-blur-xs"
          onClick={() => setDrawerOpen(false)}
        >
          <form
            onSubmit={handleSubmit}
            onClick={(e) => e.stopPropagation()}
            className="flex h-full w-full max-w-lg flex-col overflow-y-auto border-l border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6 shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-3">
              <h2 className="font-serif text-xl font-bold">
                {editing ? 'Edit Banner' : 'Add New Banner'}
              </h2>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                aria-label="Close drawer"
                className="rounded p-1 hover:bg-[var(--bg-subtle)]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 space-y-4 text-xs">
              {drawerError && (
                <div
                  role="alert"
                  className="rounded-xl border border-red-300 bg-red-50 px-3 py-2 text-xs font-medium text-[var(--status-danger)] dark:border-red-900/60 dark:bg-red-950/40"
                >
                  {drawerError}
                </div>
              )}

              <div>
                <label className="block font-semibold">Admin Title</label>
                <input
                  type="text"
                  maxLength={160}
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Deepavali Gift Box Banner"
                  className="input-field mt-1"
                />
              </div>

              <div>
                <label className="block font-semibold">
                  Desktop Image {editing ? '(leave blank to keep current)' : '(required — JPG, PNG, WebP, HEIC up to 15 MB)'}
                </label>
                <input
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp,.heic,.heif"
                  required={!editing}
                  onChange={(e) => {
                    setDrawerError(null);
                    setDesktopFile(e.target.files?.[0] || null);
                  }}
                  className="input-field mt-1"
                />
                {desktopFile && (
                  <p className="mt-1 text-[10px] text-[var(--text-muted)]">
                    Selected: {desktopFile.name} ({(desktopFile.size / (1024 * 1024)).toFixed(2)} MB)
                  </p>
                )}
              </div>

              <div>
                <label className="block font-semibold">
                  Mobile Image (optional — auto-resized from desktop if omitted, max 15 MB)
                </label>
                <input
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp,.heic,.heif"
                  onChange={(e) => {
                    setDrawerError(null);
                    setMobileFile(e.target.files?.[0] || null);
                  }}
                  className="input-field mt-1"
                />
                {mobileFile && (
                  <p className="mt-1 text-[10px] text-[var(--text-muted)]">
                    Selected: {mobileFile.name} ({(mobileFile.size / (1024 * 1024)).toFixed(2)} MB)
                  </p>
                )}
              </div>

              <div>
                <label className="block font-semibold">Overlay Heading (optional)</label>
                <input
                  type="text"
                  maxLength={200}
                  value={heading}
                  onChange={(e) => setHeading(e.target.value)}
                  className="input-field mt-1"
                />
              </div>

              <div>
                <label className="block font-semibold">Overlay Subtext (optional)</label>
                <textarea
                  rows={2}
                  maxLength={400}
                  value={subtext}
                  onChange={(e) => setSubtext(e.target.value)}
                  className="input-field mt-1"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block font-semibold">Button Label (optional)</label>
                  <input
                    type="text"
                    maxLength={80}
                    value={buttonLabel}
                    onChange={(e) => setButtonLabel(e.target.value)}
                    placeholder="Shop Now"
                    className="input-field mt-1"
                  />
                </div>
                <div>
                  <label className="block font-semibold">Button Link (optional)</label>
                  <input
                    type="text"
                    maxLength={500}
                    value={buttonLink}
                    onChange={(e) => setButtonLink(e.target.value)}
                    placeholder="/shop"
                    className="input-field mt-1"
                  />
                </div>
              </div>

              <div>
                <label className="block font-semibold">Image Alt Text (accessibility)</label>
                <input
                  type="text"
                  maxLength={255}
                  value={altText}
                  onChange={(e) => setAltText(e.target.value)}
                  className="input-field mt-1"
                />
              </div>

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

            <div className="mt-6 flex items-center justify-end gap-2 border-t border-[var(--border-subtle)] pt-4">
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                className="btn-secondary px-4 py-2 text-xs"
              >
                Cancel
              </button>
              <button type="submit" disabled={submitting} className="btn-primary px-5 py-2 text-xs">
                {submitting ? 'Uploading & Converting...' : editing ? 'Save Changes' : 'Create Banner'}
              </button>
            </div>
          </form>
        </div>
      )}

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete Banner?"
        message={`This will permanently remove "${deleteTarget?.title || ''}" and delete its image files from disk.`}
        confirmLabel="Delete Banner"
        danger
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void handleDelete()}
      />
    </AdminLayout>
  );
}
