import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, ChevronLeft, ChevronRight, Play, X } from 'lucide-react';
import { formatInr } from '../api/client';
import type { HomeVideoItem, PublicVideosPayload } from '../types';

function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return;
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    setReduced(mq.matches);
    const handler = (e: MediaQueryListEvent) => setReduced(e.matches);
    mq.addEventListener?.('change', handler);
    return () => mq.removeEventListener?.('change', handler);
  }, []);
  return reduced;
}

function useResponsiveVisibleCount(configuredMax: number): number {
  const compute = useCallback(() => {
    if (typeof window === 'undefined') return Math.min(5, configuredMax);
    const w = window.innerWidth;
    if (w >= 1024) return Math.max(1, Math.min(5, configuredMax));
    if (w >= 640) return Math.max(1, Math.min(3, configuredMax));
    return Math.max(1, Math.min(2, configuredMax));
  }, [configuredMax]);

  const [count, setCount] = useState<number>(compute);

  useEffect(() => {
    setCount(compute());
    const onResize = () => setCount(compute());
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, [compute]);

  return count;
}

function VideoTile({
  video,
  inView,
  reducedMotion,
  onOpen,
}: {
  video: HomeVideoItem;
  inView: boolean;
  reducedMotion: boolean;
  onOpen: (v: HomeVideoItem) => void;
}) {
  const ref = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (inView && !reducedMotion) {
      const p = el.play();
      if (p && typeof p.catch === 'function') {
        p.catch(() => {
          // Autoplay may be blocked by browser policy; poster stays visible
        });
      }
    } else {
      el.pause();
    }
  }, [inView, reducedMotion]);

  return (
    <article className="card-surface group flex h-full flex-col overflow-hidden transition-shadow hover:shadow-md">
      <button
        type="button"
        onClick={() => onOpen(video)}
        aria-label={`Play ${video.title} with sound`}
        className="relative block aspect-[9/14] w-full overflow-hidden bg-black/90 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)]"
      >
        <video
          ref={ref}
          muted
          playsInline
          loop
          preload="metadata"
          poster={video.poster_path || undefined}
          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.03]"
        >
          {video.webm_path && <source src={video.webm_path} type="video/webm" />}
          {video.mp4_path && <source src={video.mp4_path} type="video/mp4" />}
        </video>
        <span
          aria-hidden="true"
          className="absolute inset-0 flex items-center justify-center bg-black/15 opacity-90 transition-opacity group-hover:bg-black/30"
        >
          <span className="flex h-11 w-11 items-center justify-center rounded-full bg-white/90 text-[#9C2220] shadow-lg transition-transform group-hover:scale-110">
            <Play className="h-5 w-5 fill-current pl-0.5" />
          </span>
        </span>
      </button>

      <div className="flex flex-1 flex-col justify-between p-3">
        <h3 className="line-clamp-2 font-serif text-sm font-bold text-[var(--text-primary)]">
          {video.title}
        </h3>
        {video.product_slug && video.product_name && (
          <Link
            to={`/products/${video.product_slug}`}
            className="mt-2 inline-flex items-center justify-between gap-2 rounded-lg bg-[var(--bg-subtle)] px-2.5 py-1.5 text-[11px] font-semibold text-[#9C2220] transition-colors hover:bg-[var(--accent-pastel)] dark:text-[var(--brand-primary)]"
          >
            <span className="truncate">
              {video.product_name}
              {video.product_price_inr ? ` · ${formatInr(video.product_price_inr)}` : ''}
            </span>
            <ArrowRight className="h-3 w-3 shrink-0" aria-hidden="true" />
          </Link>
        )}
      </div>
    </article>
  );
}

export function VideoRow({ data }: { data: PublicVideosPayload | null }) {
  const items = data && data.enabled ? data.items : [];
  const reducedMotion = usePrefersReducedMotion();
  const visibleCount = useResponsiveVisibleCount(data?.visible_count || 5);
  const autoplaySeconds = Math.max(2, Math.min(30, data?.autoplay_seconds || 6));

  const [startIndex, setStartIndex] = useState(0);
  const [sectionInView, setSectionInView] = useState(false);
  const [hoverPaused, setHoverPaused] = useState(false);
  const [modalVideo, setModalVideo] = useState<HomeVideoItem | null>(null);
  const sectionRef = useRef<HTMLElement | null>(null);
  const touchStartX = useRef<number | null>(null);

  const count = items.length;
  const stepSize = Math.min(visibleCount, count || 1);
  const canPage = count > stepSize;

  useEffect(() => {
    const node = sectionRef.current;
    if (!node || typeof IntersectionObserver === 'undefined') {
      setSectionInView(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        setSectionInView(entries.some((entry) => entry.isIntersecting));
      },
      { threshold: 0.2 },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [count]);

  const pageNext = useCallback(() => {
    if (!canPage) return;
    setStartIndex((prev) => (prev + stepSize) % count);
  }, [canPage, stepSize, count]);

  const pagePrev = useCallback(() => {
    if (!canPage) return;
    setStartIndex((prev) => (prev - stepSize + count) % count);
  }, [canPage, stepSize, count]);

  useEffect(() => {
    if (!canPage || reducedMotion || hoverPaused || modalVideo || !sectionInView) return;
    const timer = window.setInterval(pageNext, autoplaySeconds * 1000);
    return () => window.clearInterval(timer);
  }, [canPage, reducedMotion, hoverPaused, modalVideo, sectionInView, autoplaySeconds, pageNext]);

  useEffect(() => {
    if (!modalVideo) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setModalVideo(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [modalVideo]);

  if (!data || !data.enabled || count === 0) {
    return null;
  }

  const displayedVideos: HomeVideoItem[] = [];
  const take = Math.min(stepSize, count);
  for (let i = 0; i < take; i += 1) {
    displayedVideos.push(items[(startIndex + i) % count]);
  }

  const handleTouchStart = (e: React.TouchEvent<HTMLDivElement>) => {
    touchStartX.current = e.touches[0]?.clientX ?? null;
  };
  const handleTouchEnd = (e: React.TouchEvent<HTMLDivElement>) => {
    const startX = touchStartX.current;
    const endX = e.changedTouches[0]?.clientX ?? null;
    if (startX !== null && endX !== null) {
      const delta = endX - startX;
      if (delta <= -45) pageNext();
      else if (delta >= 45) pagePrev();
    }
    touchStartX.current = null;
  };

  const gridColsClass =
    visibleCount === 1
      ? 'grid-cols-1'
      : visibleCount === 2
        ? 'grid-cols-2'
        : visibleCount === 3
          ? 'grid-cols-3'
          : visibleCount === 4
            ? 'grid-cols-4'
            : 'grid-cols-5';

  return (
    <section
      ref={sectionRef}
      aria-labelledby="video-row-heading"
      onMouseEnter={() => setHoverPaused(true)}
      onMouseLeave={() => setHoverPaused(false)}
      className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8"
    >
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-bold uppercase tracking-widest text-[var(--accent-earth)]">
            Inside Our Craft
          </p>
          <h2
            id="video-row-heading"
            className="mt-1 font-serif text-2xl font-bold text-[#9C2220] dark:text-[var(--text-primary)] sm:text-3xl"
          >
            Watch &amp; Explore Our Soaps
          </h2>
        </div>

        {canPage && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={pagePrev}
              aria-label="Previous videos"
              className="rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-2 text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-subtle)]"
            >
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={pageNext}
              aria-label="Next videos"
              className="rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-2 text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-subtle)]"
            >
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        )}
      </div>

      <div
        onTouchStart={handleTouchStart}
        onTouchEnd={handleTouchEnd}
        className={`mt-6 grid gap-3 sm:gap-4 ${gridColsClass}`}
      >
        {displayedVideos.map((vid) => (
          <VideoTile
            key={vid.id}
            video={vid}
            inView={sectionInView && !modalVideo}
            reducedMotion={reducedMotion}
            onOpen={setModalVideo}
          />
        ))}
      </div>

      {modalVideo && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={modalVideo.title}
          onClick={() => setModalVideo(null)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="relative w-full max-w-2xl overflow-hidden rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-4 py-3">
              <h3 className="truncate font-serif text-base font-bold text-[var(--text-primary)]">
                {modalVideo.title}
              </h3>
              <button
                type="button"
                onClick={() => setModalVideo(null)}
                aria-label="Close video player"
                className="rounded-full p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
            <div className="bg-black">
              <video
                key={modalVideo.id}
                controls
                autoPlay
                playsInline
                poster={modalVideo.poster_path || undefined}
                className="max-h-[70dvh] w-full object-contain"
              >
                {modalVideo.webm_path && <source src={modalVideo.webm_path} type="video/webm" />}
                {modalVideo.mp4_path && <source src={modalVideo.mp4_path} type="video/mp4" />}
              </video>
            </div>
            {modalVideo.product_slug && modalVideo.product_name && (
              <div className="flex items-center justify-between gap-3 px-4 py-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-bold text-[var(--text-primary)]">
                    {modalVideo.product_name}
                  </p>
                  {modalVideo.product_price_inr && (
                    <p className="text-xs text-[var(--text-muted)]">
                      {formatInr(modalVideo.product_price_inr)}
                    </p>
                  )}
                </div>
                <Link
                  to={`/products/${modalVideo.product_slug}`}
                  onClick={() => setModalVideo(null)}
                  className="btn-primary shrink-0 px-4 py-2 text-xs"
                >
                  View Product
                </Link>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
