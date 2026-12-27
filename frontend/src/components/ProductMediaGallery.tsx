import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight, Maximize2, Play, X, ZoomIn } from 'lucide-react';
import type { ProductImage, ProductVideo } from '../types';

const VIDEO_LABEL_TEXT: Record<string, string> = {
  features: 'Features',
  packaging: 'Packaging',
  how_its_made: "How it's made",
};

type MediaSlide =
  | { kind: 'image'; id: string; image: ProductImage }
  | { kind: 'video'; id: string; video: ProductVideo };

export function ProductMediaGallery({
  productName,
  images,
  videos = [],
  stageBgClass = 'bg-[var(--bg-subtle)]',
  cardBorderClass = 'border-[var(--border-subtle)]',
  onActiveImageChange,
}: {
  productName: string;
  images: ProductImage[];
  videos?: ProductVideo[];
  stageBgClass?: string;
  cardBorderClass?: string;
  onActiveImageChange?: (url: string) => void;
}) {
  const readyVideos = videos.filter(
    (v) => v.processing_status === 'ready' && (v.webm_path || v.mp4_path),
  );
  const slides: MediaSlide[] = [
    ...images.map((image) => ({ kind: 'image' as const, id: `img-${image.id}`, image })),
    ...readyVideos.map((video) => ({ kind: 'video' as const, id: `vid-${video.id}`, video })),
  ];

  const initialIdx = Math.max(
    0,
    images.findIndex((i) => i.is_primary),
  );
  const [activeIdx, setActiveIdx] = useState(initialIdx);
  const [zoomOrigin, setZoomOrigin] = useState<{ x: number; y: number } | null>(null);
  const [lightboxOpen, setLightboxOpen] = useState(false);
  const [playingVideoId, setPlayingVideoId] = useState<string | null>(null);
  const touchStartX = useRef<number | null>(null);

  useEffect(() => {
    setActiveIdx(initialIdx);
    setPlayingVideoId(null);
  }, [productName, initialIdx]);

  const count = slides.length;
  const safeIdx = count > 0 ? activeIdx % count : 0;
  const current = slides[safeIdx];

  useEffect(() => {
    if (current?.kind === 'image' && onActiveImageChange) {
      onActiveImageChange(current.image.file_path);
    }
  }, [current, onActiveImageChange]);

  const goNext = useCallback(() => {
    if (count <= 1) return;
    setPlayingVideoId(null);
    setActiveIdx((prev) => (prev + 1) % count);
  }, [count]);

  const goPrev = useCallback(() => {
    if (count <= 1) return;
    setPlayingVideoId(null);
    setActiveIdx((prev) => (prev - 1 + count) % count);
  }, [count]);

  useEffect(() => {
    if (!lightboxOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setLightboxOpen(false);
      else if (e.key === 'ArrowRight') goNext();
      else if (e.key === 'ArrowLeft') goPrev();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [lightboxOpen, goNext, goPrev]);

  if (count === 0) {
    return (
      <div className={`flex aspect-square items-center justify-center rounded-3xl border ${stageBgClass} ${cardBorderClass}`}>
        <img
          src="/images/brand/logo.png"
          alt={productName}
          className="h-32 w-32 object-contain opacity-60"
        />
      </div>
    );
  }

  const handleTouchStart = (e: React.TouchEvent) => {
    touchStartX.current = e.touches[0]?.clientX ?? null;
  };
  const handleTouchEnd = (e: React.TouchEvent) => {
    const startX = touchStartX.current;
    const endX = e.changedTouches[0]?.clientX ?? null;
    if (startX !== null && endX !== null) {
      const delta = endX - startX;
      if (delta <= -45) goNext();
      else if (delta >= 45) goPrev();
    }
    touchStartX.current = null;
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = Math.max(0, Math.min(100, ((e.clientX - rect.left) / rect.width) * 100));
    const y = Math.max(0, Math.min(100, ((e.clientY - rect.top) / rect.height) * 100));
    setZoomOrigin({ x, y });
  };

  const renderThumbnailStrip = (orientation: 'vertical' | 'horizontal') => (
    <div
      className={
        orientation === 'vertical'
          ? 'hidden max-h-[480px] w-20 shrink-0 flex-col gap-2.5 overflow-y-auto pr-1 lg:flex'
          : 'mt-3 flex gap-2.5 overflow-x-auto pb-1 lg:hidden'
      }
    >
      {slides.map((slide, idx) => {
        const selected = idx === safeIdx;
        if (slide.kind === 'image') {
          return (
            <button
              key={slide.id}
              type="button"
              onClick={() => {
                setPlayingVideoId(null);
                setActiveIdx(idx);
              }}
              aria-label={`View photo ${idx + 1} of ${productName}`}
              aria-current={selected ? 'true' : undefined}
              className={`h-16 w-16 shrink-0 overflow-hidden rounded-xl border-2 bg-[var(--bg-subtle)] p-0.5 transition-all lg:h-[72px] lg:w-[72px] ${
                selected
                  ? 'border-[var(--brand-primary)] ring-1 ring-[var(--brand-primary)]/40'
                  : 'border-[var(--border-subtle)] opacity-80 hover:opacity-100'
              }`}
            >
              <img
                src={slide.image.file_path}
                alt={slide.image.alt_text}
                loading="lazy"
                className="h-full w-full rounded-lg object-contain"
              />
            </button>
          );
        }

        const labelText = VIDEO_LABEL_TEXT[slide.video.label] || slide.video.title;
        return (
          <button
            key={slide.id}
            type="button"
            onClick={() => {
              setPlayingVideoId(null);
              setActiveIdx(idx);
            }}
            aria-label={`View video: ${labelText} — ${slide.video.title}`}
            aria-current={selected ? 'true' : undefined}
            className={`relative h-16 w-16 shrink-0 overflow-hidden rounded-xl border-2 bg-black/85 transition-all lg:h-[72px] lg:w-[72px] ${
              selected
                ? 'border-[var(--brand-primary)] ring-1 ring-[var(--brand-primary)]/40'
                : 'border-[var(--border-subtle)] opacity-85 hover:opacity-100'
            }`}
          >
            {slide.video.poster_path ? (
              <img
                src={slide.video.poster_path}
                alt={slide.video.title}
                loading="lazy"
                className="h-full w-full object-cover opacity-80"
              />
            ) : (
              <div className="h-full w-full bg-[#9C2220]/70" />
            )}
            <span
              aria-hidden="true"
              className="absolute inset-0 flex items-center justify-center bg-black/25"
            >
              <span className="flex h-6 w-6 items-center justify-center rounded-full bg-white/95 text-[#9C2220] shadow">
                <Play className="h-3.5 w-3.5 fill-current pl-0.5" />
              </span>
            </span>
            <span className="absolute bottom-0 left-0 right-0 truncate bg-black/75 px-1 py-0.5 text-[8px] font-bold uppercase tracking-wide text-white">
              {labelText}
            </span>
          </button>
        );
      })}
    </div>
  );

  return (
    <div className="flex flex-col lg:flex-row lg:gap-3">
      {/* Side thumbnail rail on desktop */}
      {count > 1 && renderThumbnailStrip('vertical')}

      {/* Main Stage */}
      <div className="min-w-0 flex-1">
        <div
          onTouchStart={handleTouchStart}
          onTouchEnd={handleTouchEnd}
          className={`group relative overflow-hidden rounded-3xl border shadow-sm ${stageBgClass} ${cardBorderClass}`}
        >
          {current.kind === 'image' ? (
            <div
              onMouseMove={handleMouseMove}
              onMouseLeave={() => setZoomOrigin(null)}
              onClick={() => setLightboxOpen(true)}
              className="relative aspect-square w-full cursor-zoom-in overflow-hidden p-4"
            >
              <img
                src={current.image.file_path}
                alt={current.image.alt_text || productName}
                width={768}
                height={768}
                style={
                  zoomOrigin
                    ? {
                        transform: 'scale(1.9)',
                        transformOrigin: `${zoomOrigin.x}% ${zoomOrigin.y}%`,
                      }
                    : undefined
                }
                className="h-full w-full object-contain drop-shadow-sm transition-transform duration-150"
              />
              <span className="pointer-events-none absolute bottom-3 right-3 inline-flex items-center gap-1 rounded-full bg-black/55 px-2.5 py-1 text-[11px] font-semibold text-white opacity-90 backdrop-blur-xs">
                <ZoomIn className="h-3.5 w-3.5" aria-hidden="true" />
                Hover to zoom · Tap full-screen
              </span>
            </div>
          ) : (
            <div className="relative aspect-square w-full overflow-hidden bg-black">
              {playingVideoId === current.video.id ? (
                <video
                  key={current.video.id}
                  controls
                  autoPlay
                  playsInline
                  poster={current.video.poster_path || undefined}
                  className="h-full w-full object-contain"
                >
                  {current.video.webm_path && (
                    <source src={current.video.webm_path} type="video/webm" />
                  )}
                  {current.video.mp4_path && (
                    <source src={current.video.mp4_path} type="video/mp4" />
                  )}
                </video>
              ) : (
                <button
                  type="button"
                  onClick={() => setPlayingVideoId(current.video.id)}
                  aria-label={`Play video: ${current.video.title}`}
                  className="relative flex h-full w-full items-center justify-center bg-black text-white"
                >
                  {current.video.poster_path && (
                    <img
                      src={current.video.poster_path}
                      alt={current.video.title}
                      className="h-full w-full object-cover opacity-85"
                    />
                  )}
                  <span className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-black/25">
                    <span className="flex h-16 w-16 items-center justify-center rounded-full bg-white/95 text-[#9C2220] shadow-xl transition-transform hover:scale-105">
                      <Play className="h-7 w-7 fill-current pl-1" aria-hidden="true" />
                    </span>
                    <span className="rounded-full bg-black/65 px-3 py-1 text-xs font-semibold">
                      {VIDEO_LABEL_TEXT[current.video.label] || 'Video'} · Tap to play
                    </span>
                  </span>
                </button>
              )}
            </div>
          )}

          {/* Arrows */}
          {count > 1 && (
            <>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  goPrev();
                }}
                aria-label="Previous media"
                className="absolute left-2.5 top-1/2 z-10 -translate-y-1/2 rounded-full bg-black/45 p-2 text-white backdrop-blur-xs transition-colors hover:bg-black/70"
              >
                <ChevronLeft className="h-5 w-5" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  goNext();
                }}
                aria-label="Next media"
                className="absolute right-2.5 top-1/2 z-10 -translate-y-1/2 rounded-full bg-black/45 p-2 text-white backdrop-blur-xs transition-colors hover:bg-black/70"
              >
                <ChevronRight className="h-5 w-5" aria-hidden="true" />
              </button>
            </>
          )}

          {/* Top-right full-screen & counter */}
          <div className="absolute right-3 top-3 z-10 flex items-center gap-2">
            {count > 1 && (
              <span className="rounded-full bg-black/55 px-2.5 py-1 text-[11px] font-semibold text-white">
                {safeIdx + 1} / {count}
              </span>
            )}
            <button
              type="button"
              onClick={() => setLightboxOpen(true)}
              aria-label="Open full-screen gallery"
              className="rounded-full bg-black/55 p-1.5 text-white transition-colors hover:bg-black/80"
            >
              <Maximize2 className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>

        {/* Horizontal thumbnail strip on mobile */}
        {count > 1 && renderThumbnailStrip('horizontal')}
      </div>

      {/* Full-screen Lightbox Modal */}
      {lightboxOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`${productName} full-screen gallery`}
          onClick={() => setLightboxOpen(false)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 p-4"
        >
          <button
            type="button"
            onClick={() => setLightboxOpen(false)}
            aria-label="Close full-screen view"
            className="absolute right-4 top-4 rounded-full bg-white/15 p-2 text-white hover:bg-white/25"
          >
            <X className="h-6 w-6" aria-hidden="true" />
          </button>

          {count > 1 && (
            <>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  goPrev();
                }}
                aria-label="Previous item in full-screen view"
                className="absolute left-4 top-1/2 -translate-y-1/2 rounded-full bg-white/15 p-3 text-white hover:bg-white/25"
              >
                <ChevronLeft className="h-6 w-6" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  goNext();
                }}
                aria-label="Next item in full-screen view"
                className="absolute right-4 top-1/2 -translate-y-1/2 rounded-full bg-white/15 p-3 text-white hover:bg-white/25"
              >
                <ChevronRight className="h-6 w-6" aria-hidden="true" />
              </button>
            </>
          )}

          <div onClick={(e) => e.stopPropagation()} className="max-h-[85dvh] max-w-4xl">
            {current.kind === 'image' ? (
              <img
                src={current.image.file_path}
                alt={current.image.alt_text || productName}
                className="max-h-[82dvh] max-w-full rounded-xl object-contain"
              />
            ) : (
              <video
                key={`lb-${current.video.id}`}
                controls
                playsInline
                poster={current.video.poster_path || undefined}
                className="max-h-[82dvh] max-w-full rounded-xl bg-black"
              >
                {current.video.webm_path && (
                  <source src={current.video.webm_path} type="video/webm" />
                )}
                {current.video.mp4_path && (
                  <source src={current.video.mp4_path} type="video/mp4" />
                )}
              </video>
            )}
            <p className="mt-2 text-center text-xs text-white/80">
              {current.kind === 'image'
                ? current.image.alt_text || productName
                : `${VIDEO_LABEL_TEXT[current.video.label] || 'Video'} — ${current.video.title}`}{' '}
              ({safeIdx + 1} / {count})
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
