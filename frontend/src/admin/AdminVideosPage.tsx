import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowDown,
  ArrowUp,
  Edit3,
  Plus,
  RefreshCw,
  RotateCw,
  Trash2,
  X,
} from 'lucide-react';
import { apiFetch } from '../api/client';
import { ConfirmModal } from '../components/ConfirmModal';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useToast } from '../context/ToastContext';
import type {
  HomepagePickerOptions,
  HomepageSettings,
  HomeVideoItem,
  VideoProcessingStatus,
} from '../types';
import { AdminLayout } from './AdminLayout';

const STATUS_STYLE: Record<VideoProcessingStatus, string> = {
  uploading: 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200',
  converting: 'bg-blue-100 text-blue-900 dark:bg-blue-950 dark:text-blue-200',
  ready: 'bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200',
  failed: 'bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-200',
};

const STATUS_LABEL: Record<VideoProcessingStatus, string> = {
  uploading: 'Uploading',
  converting: 'Converting',
  ready: 'Ready',
  failed: 'Failed',
};

export function AdminVideosPage() {
  const { hasPermission } = useAdminAuth();
  const { showToast } = useToast();
  const canManage = hasPermission('homepage.manage');

  const [videos, setVideos] = useState<HomeVideoItem[]>([]);
  const [settings, setSettings] = useState<HomepageSettings | null>(null);
  const [options, setOptions] = useState<HomepagePickerOptions>({ products: [], coupons: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<HomeVideoItem | null>(null);
  const [title, setTitle] = useState('');
  const [productId, setProductId] = useState('');
  const [isActive, setIsActive] = useState(true);
  const [videoFile, setVideoFile] = useState<File | null>(null);
  const [posterFile, setPosterFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<HomeVideoItem | null>(null);

  const loadAll = useCallback(
    async (silent = false) => {
      if (!canManage) {
        setLoading(false);
        return;
      }
      if (!silent) {
        setLoading(true);
        setError(null);
      }
      try {
        const [rows, cfg, opts] = await Promise.all([
          apiFetch<HomeVideoItem[]>('/api/v1/admin/home-videos'),
          apiFetch<HomepageSettings>('/api/v1/admin/homepage-settings'),
          apiFetch<HomepagePickerOptions>('/api/v1/admin/homepage-options'),
        ]);
        setVideos(Array.isArray(rows) ? rows : []);
        setSettings(cfg);
        setOptions(opts || { products: [], coupons: [] });
      } catch (err) {
        if (!silent) {
          setError(err instanceof Error ? err.message : 'Unable to load videos.');
        }
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [canManage],
  );

  useEffect(() => {
    void loadAll(false);
  }, [loadAll]);

  // Poll automatically while any video is uploading or converting
  const hasProcessing = videos.some(
    (v) => v.processing_status === 'uploading' || v.processing_status === 'converting',
  );
  useEffect(() => {
    if (!canManage || !hasProcessing) return;
    const timer = window.setInterval(() => {
      void loadAll(true);
    }, 4000);
    return () => window.clearInterval(timer);
  }, [canManage, hasProcessing, loadAll]);

  const openCreate = () => {
    setEditing(null);
    setTitle('');
    setProductId('');
    setIsActive(true);
    setVideoFile(null);
    setPosterFile(null);
    setModalOpen(true);
  };

  const openEdit = (v: HomeVideoItem) => {
    setEditing(v);
    setTitle(v.title);
    setProductId(v.product_id || '');
    setIsActive(Boolean(v.is_active));
    setVideoFile(null);
    setPosterFile(null);
    setModalOpen(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing && !videoFile) {
      showToast('Please select a video file to upload.', 'error');
      return;
    }
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append('title', title.trim());
      fd.append('product_id', productId);
      fd.append('is_active', String(isActive));
      if (videoFile) fd.append('video', videoFile);
      if (posterFile) fd.append('poster', posterFile);

      if (editing) {
        await apiFetch(`/api/v1/admin/home-videos/${editing.id}`, {
          method: 'PATCH',
          body: fd,
        });
        showToast(
          videoFile ? 'Video updated & queued for background conversion.' : 'Video updated.',
          'success',
        );
      } else {
        await apiFetch('/api/v1/admin/home-videos', {
          method: 'POST',
          body: fd,
        });
        showToast('Video uploaded! Converting in background (WebM + MP4 + Poster).', 'success');
      }
      setModalOpen(false);
      await loadAll(false);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to upload video.', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggle = async (v: HomeVideoItem) => {
    try {
      const updated = await apiFetch<HomeVideoItem>(`/api/v1/admin/home-videos/${v.id}/toggle`, {
        method: 'POST',
        body: JSON.stringify({ is_active: !v.is_active }),
      });
      setVideos((prev) => prev.map((x) => (x.id === v.id ? updated : x)));
      showToast(`Video ${updated.is_active ? 'activated' : 'hidden'}.`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to toggle video.', 'error');
    }
  };

  const handleRetry = async (v: HomeVideoItem) => {
    try {
      const updated = await apiFetch<HomeVideoItem>(`/api/v1/admin/home-videos/${v.id}/retry`, {
        method: 'POST',
      });
      setVideos((prev) => prev.map((x) => (x.id === v.id ? updated : x)));
      showToast('Video queued for retry conversion.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to retry conversion.', 'error');
    }
  };

  const handleMove = async (index: number, delta: -1 | 1) => {
    const nextIdx = index + delta;
    if (nextIdx < 0 || nextIdx >= videos.length) return;
    const reordered = [...videos];
    const [moved] = reordered.splice(index, 1);
    reordered.splice(nextIdx, 0, moved);
    setVideos(reordered);
    try {
      const saved = await apiFetch<HomeVideoItem[]>('/api/v1/admin/home-videos/reorder', {
        method: 'POST',
        body: JSON.stringify({ item_ids: reordered.map((x) => x.id) }),
      });
      setVideos(saved);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to reorder videos.', 'error');
      await loadAll(false);
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await apiFetch(`/api/v1/admin/home-videos/${deleteTarget.id}`, { method: 'DELETE' });
      showToast('Video and converted files deleted from disk.', 'info');
      setDeleteTarget(null);
      await loadAll(false);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to delete video.', 'error');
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
          home_videos_enabled: settings.home_videos_enabled,
          home_video_visible_count: Number(settings.home_video_visible_count),
          home_video_autoplay_seconds: Number(settings.home_video_autoplay_seconds),
        }),
      });
      setSettings(updated);
      showToast('Video row settings saved.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save settings.', 'error');
    } finally {
      setSavingSettings(false);
    }
  };

  return (
    <AdminLayout>
      <SEOHead
        title="Admin — Homepage Videos"
        description="Upload and manage auto-playing homepage videos with automatic FFmpeg conversion."
        canonicalPath="/admin/videos"
        noIndex
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold">Auto-Playing Video Row</h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Upload MP4, MOV, AVI, MKV, WebM, or 3GP (up to 200 MB). The server converts each video to VP9 WebM, H.264 MP4 (&le;720p), and a WebP poster automatically. Only <strong>Ready</strong> videos appear on the storefront.
          </p>
        </div>
        {canManage && (
          <button type="button" onClick={openCreate} className="btn-primary px-4 py-2 text-xs">
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Upload Video
          </button>
        )}
      </div>

      {!canManage ? (
        <div className="card-surface mt-6 p-6 text-sm text-[var(--text-muted)]">
          You do not have permission (`homepage.manage`) to manage homepage videos.
        </div>
      ) : loading ? (
        <div className="card-surface mt-6 h-48 animate-pulse bg-[var(--bg-subtle)]" />
      ) : error ? (
        <div className="card-surface mt-6 flex items-center justify-between gap-4 border-red-200 bg-red-50/70 p-5 text-sm dark:border-red-900/50 dark:bg-red-950/30">
          <span className="text-[var(--status-danger)]">{error}</span>
          <button type="button" onClick={() => void loadAll(false)} className="btn-secondary px-3 py-1.5 text-xs">
            <RefreshCw className="h-3.5 w-3.5" /> Retry
          </button>
        </div>
      ) : (
        <div className="mt-6 space-y-6">
          {settings && (
            <form onSubmit={handleSaveSettings} className="card-surface p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-bold">Video Row Settings</h2>
                <Link to="/admin/settings" className="text-xs font-semibold text-[var(--brand-primary)] hover:underline">
                  All Homepage Sections →
                </Link>
              </div>
              <div className="mt-4 flex flex-wrap items-end gap-5 text-xs">
                <label className="flex items-center gap-2 font-semibold">
                  <input
                    type="checkbox"
                    checked={settings.home_videos_enabled}
                    onChange={(e) =>
                      setSettings({ ...settings, home_videos_enabled: e.target.checked })
                    }
                    className="h-4 w-4 accent-[var(--brand-primary)]"
                  />
                  Section Enabled
                </label>
                <div>
                  <label className="block font-semibold">Visible Count (Desktop, 1–5)</label>
                  <input
                    type="number"
                    min={1}
                    max={5}
                    value={settings.home_video_visible_count}
                    onChange={(e) =>
                      setSettings({
                        ...settings,
                        home_video_visible_count: Number(e.target.value),
                      })
                    }
                    className="input-field mt-1 w-24 py-1.5"
                  />
                </div>
                <div>
                  <label className="block font-semibold">Auto-Advance (seconds)</label>
                  <input
                    type="number"
                    min={2}
                    max={30}
                    value={settings.home_video_autoplay_seconds}
                    onChange={(e) =>
                      setSettings({
                        ...settings,
                        home_video_autoplay_seconds: Number(e.target.value),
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

          <div className="card-surface overflow-x-auto">
            {videos.length === 0 ? (
              <div className="p-10 text-center text-sm text-[var(--text-muted)]">
                No homepage videos uploaded yet. Click <strong>Upload Video</strong> to add your first reel.
              </div>
            ) : (
              <table className="w-full min-w-[720px] text-left text-xs">
                <thead className="border-b border-[var(--border-subtle)] uppercase text-[var(--text-muted)]">
                  <tr>
                    <th className="px-4 py-3">Order</th>
                    <th className="px-4 py-3">Poster</th>
                    <th className="px-4 py-3">Title &amp; Product</th>
                    <th className="px-4 py-3">Conversion Status</th>
                    <th className="px-4 py-3">Visibility</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {videos.map((v, idx) => {
                    const st: VideoProcessingStatus = v.processing_status || 'uploading';
                    return (
                      <tr key={v.id}>
                        <td className="px-4 py-3">
                          <div className="flex items-center gap-1">
                            <span className="w-5 font-bold">{idx + 1}</span>
                            <button
                              type="button"
                              disabled={idx === 0}
                              onClick={() => void handleMove(idx, -1)}
                              aria-label="Move video up"
                              className="rounded border border-[var(--border-subtle)] p-1 disabled:opacity-30"
                            >
                              <ArrowUp className="h-3 w-3" />
                            </button>
                            <button
                              type="button"
                              disabled={idx === videos.length - 1}
                              onClick={() => void handleMove(idx, 1)}
                              aria-label="Move video down"
                              className="rounded border border-[var(--border-subtle)] p-1 disabled:opacity-30"
                            >
                              <ArrowDown className="h-3 w-3" />
                            </button>
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          {v.poster_path ? (
                            <img
                              src={v.poster_path}
                              alt={v.title}
                              className="h-14 w-10 rounded-lg border border-[var(--border-subtle)] object-cover"
                            />
                          ) : (
                            <div className="flex h-14 w-10 items-center justify-center rounded-lg border border-dashed border-[var(--border-subtle)] text-[9px] text-[var(--text-muted)]">
                              Pending
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <p className="font-bold text-[var(--text-primary)]">{v.title}</p>
                          {v.product_name && (
                            <p className="text-[var(--text-muted)]">Linked: {v.product_name}</p>
                          )}
                          {v.duration_seconds !== null && v.duration_seconds !== undefined && (
                            <p className="text-[10px] text-[var(--text-muted)]">
                              {v.duration_seconds.toFixed(1)}s
                            </p>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <span className={`inline-block rounded-full px-2.5 py-0.5 font-bold ${STATUS_STYLE[st]}`}>
                            {STATUS_LABEL[st]}
                          </span>
                          {st === 'failed' && v.processing_error && (
                            <p className="mt-1 max-w-xs text-[10px] text-[var(--status-danger)]">
                              {v.processing_error}
                            </p>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <button
                            type="button"
                            onClick={() => void handleToggle(v)}
                            className={`rounded-full px-2.5 py-1 text-[11px] font-bold ${
                              v.is_active
                                ? 'bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200'
                                : 'bg-[var(--bg-subtle)] text-[var(--text-muted)]'
                            }`}
                          >
                            {v.is_active ? 'Active' : 'Hidden'}
                          </button>
                        </td>
                        <td className="px-4 py-3 text-right">
                          <div className="inline-flex items-center gap-1.5">
                            {st === 'failed' && (
                              <button
                                type="button"
                                onClick={() => void handleRetry(v)}
                                title="Retry FFmpeg conversion"
                                className="inline-flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] px-2 py-1.5 text-[11px] font-semibold hover:bg-[var(--bg-subtle)]"
                              >
                                <RotateCw className="h-3 w-3" /> Retry
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => openEdit(v)}
                              aria-label={`Edit ${v.title}`}
                              className="rounded-lg border border-[var(--border-subtle)] p-1.5 hover:bg-[var(--bg-subtle)]"
                            >
                              <Edit3 className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => setDeleteTarget(v)}
                              aria-label={`Delete ${v.title}`}
                              className="rounded-lg border border-red-200 p-1.5 text-[var(--status-danger)] hover:bg-red-50 dark:border-red-900/50 dark:hover:bg-red-950/30"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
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
          aria-label={editing ? 'Edit video' : 'Upload video'}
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
                {editing ? 'Edit Video' : 'Upload Homepage Video'}
              </h2>
              <button type="button" onClick={() => setModalOpen(false)} aria-label="Close modal">
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 space-y-4 text-xs">
              <div>
                <label className="block font-semibold">Video Title</label>
                <input
                  type="text"
                  required
                  maxLength={160}
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Small-batch Lavender Meadow pour"
                  className="input-field mt-1"
                />
              </div>

              <div>
                <label className="block font-semibold">
                  Video File {editing ? '(optional — leave blank to keep current)' : '(required, max 200 MB)'}
                </label>
                <input
                  type="file"
                  accept=".mp4,.mov,.avi,.mkv,.webm,.3gp"
                  required={!editing}
                  onChange={(e) => setVideoFile(e.target.files?.[0] || null)}
                  className="input-field mt-1"
                />
              </div>

              <div>
                <label className="block font-semibold">
                  Poster Image (optional — generated from video if omitted)
                </label>
                <input
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp,.heic,.heif"
                  onChange={(e) => setPosterFile(e.target.files?.[0] || null)}
                  className="input-field mt-1"
                />
              </div>

              <div>
                <label className="block font-semibold">Optional Linked Product</label>
                <select
                  value={productId}
                  onChange={(e) => setProductId(e.target.value)}
                  className="input-field mt-1"
                >
                  <option value="">None</option>
                  {options.products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} (₹{p.price_inr})
                    </option>
                  ))}
                </select>
              </div>

              <label className="flex items-center gap-2 font-semibold">
                <input
                  type="checkbox"
                  checked={isActive}
                  onChange={(e) => setIsActive(e.target.checked)}
                  className="h-4 w-4 accent-[var(--brand-primary)]"
                />
                Active once conversion is Ready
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
                {submitting ? 'Uploading...' : editing ? 'Save Changes' : 'Upload & Convert'}
              </button>
            </div>
          </form>
        </div>
      )}

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete Video?"
        message={`This will permanently remove "${deleteTarget?.title || ''}" and delete all converted WebM/MP4/poster files from disk.`}
        confirmLabel="Delete Video"
        danger
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void handleDelete()}
      />
    </AdminLayout>
  );
}
