import React, { useState } from 'react';
import { ImagePlus, Lock, Palette, RotateCcw, Trash2, Upload } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useStoreInfo, withBrandingVersion } from '../context/StoreContext';
import { useToast } from '../context/ToastContext';
import type { PublicStoreInfo } from '../types';

interface BrandingThemeCardProps {
  form: PublicStoreInfo;
  onUpdated: (next: PublicStoreInfo) => void;
}

const DEFAULT_PRIMARY = '#9C2220';
const DEFAULT_HOVER = '#7E1B19';

export function BrandingThemeCard({ form, onUpdated }: BrandingThemeCardProps) {
  const { admin } = useAdminAuth();
  const { refreshStoreInfo } = useStoreInfo();
  const { showToast } = useToast();
  const isSuperAdmin = admin?.role === 'super_admin';

  const [tagline, setTagline] = useState(form.tagline || 'Feel the real. Be the real.');
  const [primaryHex, setPrimaryHex] = useState(form.brand_primary_hex || DEFAULT_PRIMARY);
  const [hoverHex, setHoverHex] = useState(form.brand_hover_hex || DEFAULT_HOVER);
  const [busy, setBusy] = useState<string | null>(null);

  const saveBrandingText = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy('save');
    try {
      const updated = await apiFetch<PublicStoreInfo>('/api/v1/admin/settings', {
        method: 'PATCH',
        body: JSON.stringify({
          tagline: tagline.trim(),
          brand_primary_hex: primaryHex.trim().toUpperCase(),
          brand_hover_hex: hoverHex.trim().toUpperCase(),
        }),
      });
      onUpdated(updated);
      await refreshStoreInfo();
      showToast('Branding & theme colours updated live.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save branding settings.', 'error');
    } finally {
      setBusy(null);
    }
  };

  const uploadAsset = async (
    endpoint: string,
    file: File | undefined,
    label: string,
    busyKey: string
  ) => {
    if (!file) return;
    setBusy(busyKey);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const updated = await apiFetch<PublicStoreInfo>(endpoint, {
        method: 'POST',
        body: fd,
      });
      onUpdated(updated);
      await refreshStoreInfo();
      showToast(`${label} updated successfully.`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : `Failed to upload ${label.toLowerCase()}.`, 'error');
    } finally {
      setBusy(null);
    }
  };

  const handleRestoreLogo = async () => {
    setBusy('restore');
    try {
      const updated = await apiFetch<PublicStoreInfo>('/api/v1/admin/settings/branding/logo/restore', {
        method: 'POST',
      });
      onUpdated(updated);
      await refreshStoreInfo();
      showToast('Previous logo restored.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to restore previous logo.', 'error');
    } finally {
      setBusy(null);
    }
  };

  const handleRemoveLogo = async () => {
    setBusy('remove');
    try {
      const updated = await apiFetch<PublicStoreInfo>('/api/v1/admin/settings/branding/logo', {
        method: 'DELETE',
      });
      onUpdated(updated);
      await refreshStoreInfo();
      showToast('Custom logo removed; default logo active.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to remove logo.', 'error');
    } finally {
      setBusy(null);
    }
  };

  const activeLogo = form.logo_url
    ? withBrandingVersion(form.logo_url, form.branding_version)
    : '/images/brand/logo.png';
  const activeFavicon = form.favicon_url
    ? withBrandingVersion(form.favicon_url, form.branding_version)
    : '/favicon.png';
  const activeOg = form.og_image_url
    ? withBrandingVersion(form.og_image_url, form.branding_version)
    : '/images/brand/og-preview.jpg';

  if (!isSuperAdmin) {
    return (
      <section className="card-surface p-6">
        <div className="flex items-center gap-2 text-[var(--brand-primary)]">
          <Lock className="h-5 w-5" aria-hidden="true" />
          <h2 className="text-lg font-bold text-[var(--text-primary)]">
            Website Theme Colours &amp; Branding
          </h2>
        </div>
        <p className="mt-2 text-xs text-[var(--text-muted)]">
          Only a <strong>Super Admin</strong> can change website colours, tagline, logo, favicon,
          or social sharing image.
        </p>
      </section>
    );
  }

  return (
    <section className="card-surface p-6">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-bold">
            <Palette className="h-5 w-5 text-[var(--brand-primary)]" />
            Website Branding, Logo, Favicon &amp; Theme Colours
          </h2>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Update brand colours, tagline, main website logo, independent browser/Google favicon,
            and social sharing image without editing code.
          </p>
        </div>
      </div>

      {/* Tagline & Theme Colours */}
      <form onSubmit={saveBrandingText} className="mt-5 grid gap-4 sm:grid-cols-3">
        <div className="sm:col-span-3">
          <label className="block text-xs font-semibold">Brand Tagline</label>
          <input
            type="text"
            maxLength={160}
            value={tagline}
            onChange={(e) => setTagline(e.target.value)}
            className="input-field mt-1"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold">Primary Brand Colour</label>
          <div className="mt-1 flex items-center gap-2">
            <input
              type="color"
              aria-label="Pick primary brand colour"
              value={/^#[0-9a-fA-F]{6}$/.test(primaryHex) ? primaryHex : DEFAULT_PRIMARY}
              onChange={(e) => setPrimaryHex(e.target.value.toUpperCase())}
              className="h-9 w-12 cursor-pointer rounded border border-[var(--border-subtle)] bg-transparent p-0.5"
            />
            <input
              type="text"
              maxLength={7}
              value={primaryHex}
              onChange={(e) => setPrimaryHex(e.target.value.toUpperCase())}
              className="input-field font-mono text-xs"
              placeholder="#9C2220"
            />
          </div>
        </div>
        <div>
          <label className="block text-xs font-semibold">Hover / Accent Colour</label>
          <div className="mt-1 flex items-center gap-2">
            <input
              type="color"
              aria-label="Pick hover brand colour"
              value={/^#[0-9a-fA-F]{6}$/.test(hoverHex) ? hoverHex : DEFAULT_HOVER}
              onChange={(e) => setHoverHex(e.target.value.toUpperCase())}
              className="h-9 w-12 cursor-pointer rounded border border-[var(--border-subtle)] bg-transparent p-0.5"
            />
            <input
              type="text"
              maxLength={7}
              value={hoverHex}
              onChange={(e) => setHoverHex(e.target.value.toUpperCase())}
              className="input-field font-mono text-xs"
              placeholder="#7E1B19"
            />
          </div>
        </div>
        <div className="flex items-end gap-2">
          <button type="submit" disabled={busy === 'save'} className="btn-primary text-xs">
            {busy === 'save' ? 'Saving...' : 'Save Theme'}
          </button>
          <button
            type="button"
            onClick={() => {
              setPrimaryHex(DEFAULT_PRIMARY);
              setHoverHex(DEFAULT_HOVER);
            }}
            className="btn-outline text-xs"
          >
            Reset
          </button>
        </div>
      </form>

      {/* Asset Uploads */}
      <div className="mt-6 grid gap-4 md:grid-cols-3">
        {/* Main Website Logo */}
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/50 p-4">
          <p className="text-xs font-bold">Main Website Logo</p>
          <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
            Header, footer, mobile nav &amp; admin sidebar. (Never changes favicon.)
          </p>
          <div className="mt-3 flex h-20 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-2">
            <img src={activeLogo} alt="Current main website logo" className="max-h-16 max-w-full object-contain" />
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <label className="btn-primary cursor-pointer px-3 py-1.5 text-[11px]">
              <Upload className="h-3.5 w-3.5" />
              {busy === 'logo' ? 'Uploading...' : 'Upload Logo'}
              <input
                type="file"
                accept=".jpg,.jpeg,.png,.webp,.heic,.heif"
                className="sr-only"
                disabled={busy !== null}
                onChange={(e) => {
                  void uploadAsset('/api/v1/admin/settings/branding/logo', e.target.files?.[0], 'Main logo', 'logo');
                  e.target.value = '';
                }}
              />
            </label>
            {form.previous_logo_url && (
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => void handleRestoreLogo()}
                className="btn-outline px-2.5 py-1.5 text-[11px]"
              >
                <RotateCcw className="h-3 w-3" />
                Restore
              </button>
            )}
            {form.logo_url && (
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => void handleRemoveLogo()}
                className="btn-outline px-2.5 py-1.5 text-[11px] text-red-700 dark:text-red-300"
              >
                <Trash2 className="h-3 w-3" />
                Reset
              </button>
            )}
          </div>
        </div>

        {/* Independent Favicon */}
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/50 p-4">
          <p className="text-xs font-bold">Browser &amp; Google Search Favicon</p>
          <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
            Separate square icon (PNG, WebP, or ICO). Independent from main logo.
          </p>
          <div className="mt-3 flex h-20 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-2">
            <img src={activeFavicon} alt="Current site favicon" className="h-12 w-12 object-contain" />
          </div>
          <label className="btn-outline mt-3 inline-flex cursor-pointer px-3 py-1.5 text-[11px]">
            <ImagePlus className="h-3.5 w-3.5" />
            {busy === 'favicon' ? 'Uploading...' : 'Upload Favicon'}
            <input
              type="file"
              accept=".png,.webp,.jpg,.jpeg,.ico"
              className="sr-only"
              disabled={busy !== null}
              onChange={(e) => {
                void uploadAsset(
                  '/api/v1/admin/settings/branding/favicon',
                  e.target.files?.[0],
                  'Site favicon',
                  'favicon'
                );
                e.target.value = '';
              }}
            />
          </label>
        </div>

        {/* Social Share Preview Image */}
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/50 p-4">
          <p className="text-xs font-bold">Social Sharing Image (OG Preview)</p>
          <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
            Recommended 1200×630 for WhatsApp, Facebook &amp; X link previews.
          </p>
          <div className="mt-3 flex h-20 items-center justify-center overflow-hidden rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1">
            <img src={activeOg} alt="Current social sharing image" className="max-h-full max-w-full object-cover" />
          </div>
          <label className="btn-outline mt-3 inline-flex cursor-pointer px-3 py-1.5 text-[11px]">
            <ImagePlus className="h-3.5 w-3.5" />
            {busy === 'og' ? 'Uploading...' : 'Upload OG Image'}
            <input
              type="file"
              accept=".jpg,.jpeg,.png,.webp,.heic,.heif"
              className="sr-only"
              disabled={busy !== null}
              onChange={(e) => {
                void uploadAsset(
                  '/api/v1/admin/settings/branding/og-image',
                  e.target.files?.[0],
                  'Social sharing image',
                  'og'
                );
                e.target.value = '';
              }}
            />
          </label>
        </div>
      </div>
    </section>
  );
}
