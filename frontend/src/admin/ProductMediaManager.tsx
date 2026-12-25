import React, { useCallback, useEffect, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  Film,
  ImagePlus,
  RefreshCw,
  RotateCw,
  Star,
  Trash2,
} from 'lucide-react';
import { apiFetch } from '../api/client';
import { useToast } from '../context/ToastContext';
import type { ProductImage, ProductVideo, ProductVideoLabel, VideoProcessingStatus } from '../types';

const LABEL_OPTIONS: Array<{ value: ProductVideoLabel; label: string }> = [
  { value: 'features', label: 'Features' },
  { value: 'packaging', label: 'Packaging' },
  { value: 'how_its_made', label: "How it's made" },
];

const STATUS_STYLE: Record<VideoProcessingStatus, string> = {
  uploading: 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200',
  converting: 'bg-blue-100 text-blue-900 dark:bg-blue-950 dark:text-blue-200',
  ready: 'bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200',
  failed: 'bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-200',
};

export function ProductMediaManager({
  productId,
  images,
  onImagesChange,
}: {
  productId: string;
  images: ProductImage[];
  onImagesChange: (next: ProductImage[]) => void;
}) {
  const { showToast } = useToast();
  const [videos, setVideos] = useState<ProductVideo[]>([]);
  const [videoTitle, setVideoTitle] = useState('');
  const [videoLabel, setVideoLabel] = useState<ProductVideoLabel>('features');
  const [videoFile, setVideoFile] = useState<File | null>(null);
  const [posterFile, setPosterFile] = useState<File | null>(null);
  const [uploadingPhoto, setUploadingPhoto] = useState(false);
  const [replacingImageId, setReplacingImageId] = useState<string | null>(null);
  const [uploadingVideo, setUploadingVideo] = useState(false);

  const loadVideos = useCallback(async () => {
    try {
      const rows = await apiFetch<ProductVideo[]>(`/api/v1/admin/products/${productId}/videos`);
      setVideos(Array.isArray(rows) ? rows : []);
    } catch {
      setVideos([]);
    }
  }, [productId]);

  useEffect(() => {
    void loadVideos();
  }, [loadVideos]);

  const hasPending = videos.some(
    (v) => v.processing_status === 'uploading' || v.processing_status === 'converting',
  );
  useEffect(() => {
    if (!hasPending) return;
    const timer = window.setInterval(() => void loadVideos(), 4000);
    return () => window.clearInterval(timer);
  }, [hasPending, loadVideos]);

  // --- Photo Actions ---
  const handleUploadPhoto = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setUploadingPhoto(true);
    const fd = new FormData();
    fd.append('file', file);
    try {
      const added = await apiFetch<ProductImage>(`/api/v1/admin/products/${productId}/images`, {
        method: 'POST',
        body: fd,
      });
      onImagesChange([...images, added]);
      showToast('Photo uploaded & converted to WebP.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to upload photo.', 'error');
    } finally {
      setUploadingPhoto(false);
    }
  };

  const handleReplacePhoto = async (imageId: string, e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setReplacingImageId(imageId);
    const fd = new FormData();
    fd.append('file', file);
    try {
      const updated = await apiFetch<ProductImage>(
        `/api/v1/admin/products/${productId}/images/${imageId}/replace`,
        { method: 'PUT', body: fd },
      );
      onImagesChange(images.map((i) => (i.id === imageId ? updated : i)));
      showToast('Photo replaced & converted to WebP.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to replace photo.', 'error');
    } finally {
      setReplacingImageId(null);
    }
  };

  const reorderImages = async (nextList: ProductImage[], primaryId: string) => {
    try {
      const saved = await apiFetch<ProductImage[]>(
        `/api/v1/admin/products/${productId}/images/reorder`,
        {
          method: 'PATCH',
          body: JSON.stringify({
            image_ids: nextList.map((i) => i.id),
            primary_image_id: primaryId,
          }),
        },
      );
      onImagesChange(saved);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to reorder photos.', 'error');
    }
  };

  const handleMovePhoto = (idx: number, delta: -1 | 1) => {
    const nextIdx = idx + delta;
    if (nextIdx < 0 || nextIdx >= images.length) return;
    const copy = [...images];
    const [moved] = copy.splice(idx, 1);
    copy.splice(nextIdx, 0, moved);
    const primaryId = copy.find((i) => i.is_primary)?.id || copy[0].id;
    void reorderImages(copy, primaryId);
  };

  const handleSetPrimary = (imageId: string) => {
    void reorderImages(images, imageId);
  };

  const handleDeletePhoto = async (imageId: string) => {
    try {
      await apiFetch(`/api/v1/admin/products/${productId}/images/${imageId}`, { method: 'DELETE' });
      const remaining = images.filter((i) => i.id !== imageId);
      onImagesChange(remaining);
      showToast('Photo deleted.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to delete photo.', 'error');
    }
  };

  // --- Video Actions ---
  const handleUploadVideo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!videoFile) {
      showToast('Please select a video file.', 'error');
      return;
    }
    setUploadingVideo(true);
    try {
      const fd = new FormData();
      fd.append('title', videoTitle.trim() || 'Product Video');
      fd.append('label', videoLabel);
      fd.append('video', videoFile);
      if (posterFile) fd.append('poster', posterFile);
      const created = await apiFetch<ProductVideo>(`/api/v1/admin/products/${productId}/videos`, {
        method: 'POST',
        body: fd,
      });
      setVideos((prev) => [...prev, created]);
      setVideoTitle('');
      setVideoFile(null);
      setPosterFile(null);
      showToast('Video uploaded — converting in background to WebM + MP4 + poster.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to upload video.', 'error');
    } finally {
      setUploadingVideo(false);
    }
  };

  const handleChangeVideoLabel = async (videoId: string, nextLabel: ProductVideoLabel) => {
    const fd = new FormData();
    fd.append('label', nextLabel);
    try {
      const updated = await apiFetch<ProductVideo>(
        `/api/v1/admin/products/${productId}/videos/${videoId}`,
        { method: 'PATCH', body: fd },
      );
      setVideos((prev) => prev.map((v) => (v.id === videoId ? updated : v)));
      showToast('Video label updated.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update label.', 'error');
    }
  };

  const handleMoveVideo = async (idx: number, delta: -1 | 1) => {
    const nextIdx = idx + delta;
    if (nextIdx < 0 || nextIdx >= videos.length) return;
    const copy = [...videos];
    const [moved] = copy.splice(idx, 1);
    copy.splice(nextIdx, 0, moved);
    setVideos(copy);
    try {
      const saved = await apiFetch<ProductVideo[]>(
        `/api/v1/admin/products/${productId}/videos/reorder`,
        {
          method: 'PATCH',
          body: JSON.stringify({ video_ids: copy.map((v) => v.id) }),
        },
      );
      setVideos(saved);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to reorder videos.', 'error');
      await loadVideos();
    }
  };

  const handleRetryVideo = async (videoId: string) => {
    try {
      const updated = await apiFetch<ProductVideo>(
        `/api/v1/admin/products/${productId}/videos/${videoId}/retry`,
        { method: 'POST' },
      );
      setVideos((prev) => prev.map((v) => (v.id === videoId ? updated : v)));
      showToast('Video re-queued for FFmpeg conversion.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to retry conversion.', 'error');
    }
  };

  const handleDeleteVideo = async (videoId: string) => {
    try {
      await apiFetch(`/api/v1/admin/products/${productId}/videos/${videoId}`, { method: 'DELETE' });
      setVideos((prev) => prev.filter((v) => v.id !== videoId));
      showToast('Video & converted files deleted.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to delete video.', 'error');
    }
  };

  return (
    <div className="mt-4 space-y-5">
      {/* Photos Manager (up to 20) */}
      <div className="rounded-xl border border-[var(--border-subtle)] p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-bold uppercase text-[var(--text-muted)]">
            Product Photos ({images.length}/20 — JPG, PNG, WebP, HEIC → WebP)
          </span>
          <label
            className={`btn-secondary px-3 py-1.5 text-xs ${
              images.length >= 20 || uploadingPhoto ? 'cursor-not-allowed opacity-50' : 'cursor-pointer'
            }`}
          >
            <ImagePlus className="h-4 w-4" aria-hidden="true" />
            {uploadingPhoto ? 'Uploading...' : 'Add Photo'}
            <input
              type="file"
              disabled={images.length >= 20 || uploadingPhoto}
              accept=".jpg,.jpeg,.png,.webp,.heic,.heif,image/jpeg,image/png,image/webp,image/heic,image/heif"
              onChange={(e) => void handleUploadPhoto(e)}
              className="hidden"
            />
          </label>
        </div>

        <div className="mt-3 flex flex-wrap gap-3">
          {images.map((img, idx) => (
            <div
              key={img.id}
              className="w-32 overflow-hidden rounded-xl border border-[var(--border-subtle)] p-1.5 text-[10px]"
            >
              <img
                src={img.file_path}
                alt={img.alt_text}
                className="h-20 w-full rounded bg-[var(--bg-subtle)] object-contain"
              />
              <div className="mt-1.5 flex items-center justify-between gap-1">
                <button
                  type="button"
                  title="Set as main photo"
                  onClick={() => handleSetPrimary(img.id)}
                  className={img.is_primary ? 'font-bold text-amber-600' : 'text-[var(--text-muted)]'}
                >
                  <Star className="inline h-3.5 w-3.5" />
                </button>
                <div className="flex items-center gap-0.5">
                  <button
                    type="button"
                    disabled={idx === 0}
                    onClick={() => handleMovePhoto(idx, -1)}
                    aria-label="Move photo left"
                    className="rounded border border-[var(--border-subtle)] p-0.5 disabled:opacity-30"
                  >
                    <ArrowLeft className="h-2.5 w-2.5" />
                  </button>
                  <button
                    type="button"
                    disabled={idx === images.length - 1}
                    onClick={() => handleMovePhoto(idx, 1)}
                    aria-label="Move photo right"
                    className="rounded border border-[var(--border-subtle)] p-0.5 disabled:opacity-30"
                  >
                    <ArrowRight className="h-2.5 w-2.5" />
                  </button>
                </div>
                <button
                  type="button"
                  title="Delete photo"
                  onClick={() => void handleDeletePhoto(img.id)}
                  className="text-[var(--status-danger)]"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
              <label
                className={`mt-1 flex items-center justify-center gap-1 rounded border border-[var(--border-subtle)] py-0.5 text-[10px] ${
                  replacingImageId === img.id
                    ? 'cursor-not-allowed opacity-60'
                    : 'cursor-pointer hover:bg-[var(--bg-subtle)]'
                }`}
              >
                <RefreshCw
                  className={`h-2.5 w-2.5 ${replacingImageId === img.id ? 'animate-spin' : ''}`}
                />{' '}
                {replacingImageId === img.id ? 'Replacing...' : 'Replace'}
                <input
                  type="file"
                  disabled={replacingImageId === img.id}
                  accept=".jpg,.jpeg,.png,.webp,.heic,.heif,image/jpeg,image/png,image/webp,image/heic,image/heif"
                  onChange={(e) => void handleReplacePhoto(img.id, e)}
                  className="hidden"
                />
              </label>
            </div>
          ))}
        </div>
      </div>

      {/* Videos Manager (up to 20) */}
      <div className="rounded-xl border border-[var(--border-subtle)] p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase text-[var(--text-muted)]">
            <Film className="h-3.5 w-3.5" aria-hidden="true" />
            Product Videos ({videos.length}/20 — max 200 MB, converted to WebM + MP4 ≤720p)
          </span>
        </div>

        {videos.length > 0 && (
          <div className="mt-3 space-y-2">
            {videos.map((v, idx) => (
              <div
                key={v.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] p-2.5 text-xs"
              >
                <div className="flex min-w-0 items-center gap-2.5">
                  {v.poster_path ? (
                    <img
                      src={v.poster_path}
                      alt={v.title}
                      className="h-12 w-12 shrink-0 rounded object-cover"
                    />
                  ) : (
                    <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded bg-[var(--bg-subtle)] text-[9px] text-[var(--text-muted)]">
                      Pending
                    </div>
                  )}
                  <div className="min-w-0">
                    <p className="truncate font-bold text-[var(--text-primary)]">{v.title}</p>
                    <div className="mt-0.5 flex flex-wrap items-center gap-2">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                          STATUS_STYLE[v.processing_status]
                        }`}
                      >
                        {v.processing_status}
                      </span>
                      <select
                        value={v.label}
                        onChange={(e) =>
                          void handleChangeVideoLabel(v.id, e.target.value as ProductVideoLabel)
                        }
                        className="rounded border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-1.5 py-0.5 text-[10px]"
                      >
                        {LABEL_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                    </div>
                    {v.processing_status === 'failed' && v.processing_error && (
                      <p className="mt-0.5 text-[10px] text-[var(--status-danger)]">
                        {v.processing_error}
                      </p>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    disabled={idx === 0}
                    onClick={() => void handleMoveVideo(idx, -1)}
                    aria-label="Move video earlier"
                    className="rounded border border-[var(--border-subtle)] p-1 disabled:opacity-30"
                  >
                    <ArrowLeft className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    disabled={idx === videos.length - 1}
                    onClick={() => void handleMoveVideo(idx, 1)}
                    aria-label="Move video later"
                    className="rounded border border-[var(--border-subtle)] p-1 disabled:opacity-30"
                  >
                    <ArrowRight className="h-3 w-3" />
                  </button>
                  {v.processing_status === 'failed' && (
                    <button
                      type="button"
                      onClick={() => void handleRetryVideo(v.id)}
                      className="rounded border border-[var(--border-subtle)] px-2 py-1 text-[10px] font-semibold"
                    >
                      <RotateCw className="mr-1 inline h-3 w-3" />
                      Retry
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => void handleDeleteVideo(v.id)}
                    aria-label={`Delete video ${v.title}`}
                    className="rounded border border-red-200 p-1 text-[var(--status-danger)]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {videos.length < 20 && (
          <form onSubmit={handleUploadVideo} className="mt-3 grid gap-2 sm:grid-cols-4 text-xs">
            <input
              type="text"
              required
              maxLength={160}
              placeholder="Video title"
              value={videoTitle}
              onChange={(e) => setVideoTitle(e.target.value)}
              className="input-field py-1.5"
            />
            <select
              value={videoLabel}
              onChange={(e) => setVideoLabel(e.target.value as ProductVideoLabel)}
              className="input-field py-1.5"
            >
              {LABEL_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
            <input
              type="file"
              required
              accept=".mp4,.mov,.avi,.mkv,.webm,.3gp"
              onChange={(e) => setVideoFile(e.target.files?.[0] || null)}
              className="input-field py-1"
            />
            <button
              type="submit"
              disabled={uploadingVideo}
              className="btn-primary py-1.5 text-xs"
            >
              {uploadingVideo ? 'Uploading...' : 'Add Video'}
            </button>
            <div className="sm:col-span-4">
              <label className="text-[10px] text-[var(--text-muted)]">
                Optional custom poster image (auto-extracted from video if omitted):
                <input
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp,.heic,.heif"
                  onChange={(e) => setPosterFile(e.target.files?.[0] || null)}
                  className="ml-2 text-[10px]"
                />
              </label>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
