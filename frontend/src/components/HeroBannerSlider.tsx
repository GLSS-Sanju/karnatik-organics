import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronLeft, ChevronRight, Pause, Play } from 'lucide-react';
import type { PublicBannersPayload } from '../types';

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

function isExternalUrl(url: string): boolean {
  return /^https?:\/\//i.test(url);
}

export function HeroBannerSlider({ data }: { data: PublicBannersPayload | null }) {
  const items = data && data.enabled ? data.items.slice(0, 9) : [];
  const reducedMotion = usePrefersReducedMotion();
  const [activeIndex, setActiveIndex] = useState(0);
  const [pausedByUser, setPausedByUser] = useState(false);
  const [hoverPaused, setHoverPaused] = useState(false);
  const touchStartX = useRef<number | null>(null);

  const count = items.length;
  const safeIndex = count > 0 ? activeIndex % count : 0;
  const isSingle = count === 1;
  const autoplaySeconds = Math.max(2, Math.min(30, data?.autoplay_seconds || 5));
  const isAutoPlaying = count > 1 && !reducedMotion && !pausedByUser && !hoverPaused;

  const goNext = useCallback(() => {
    if (count <= 1) return;
    setActiveIndex((prev) => (prev + 1) % count);
  }, [count]);

  const goPrev = useCallback(() => {
    if (count <= 1) return;
    setActiveIndex((prev) => (prev - 1 + count) % count);
  }, [count]);

  useEffect(() => {
    if (!isAutoPlaying) return;
    const timer = window.setInterval(goNext, autoplaySeconds * 1000);
    return () => window.clearInterval(timer);
  }, [isAutoPlaying, autoplaySeconds, goNext]);

  useEffect(() => {
    if (activeIndex >= count && count > 0) {
      setActiveIndex(0);
    }
  }, [activeIndex, count]);

  if (!data || !data.enabled || count === 0) {
    return null;
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLElement>) => {
    if (isSingle) return;
    if (e.key === 'ArrowRight') {
      e.preventDefault();
      goNext();
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      goPrev();
    }
  };

  const handleTouchStart = (e: React.TouchEvent<HTMLElement>) => {
    if (isSingle) return;
    touchStartX.current = e.touches[0]?.clientX ?? null;
    setHoverPaused(true);
  };

  const handleTouchEnd = (e: React.TouchEvent<HTMLElement>) => {
    if (isSingle) return;
    const startX = touchStartX.current;
    const endX = e.changedTouches[0]?.clientX ?? null;
    if (startX !== null && endX !== null) {
      const delta = endX - startX;
      if (delta <= -45) goNext();
      else if (delta >= 45) goPrev();
    }
    touchStartX.current = null;
    setHoverPaused(false);
  };

  const showArrows = !isSingle && data.show_arrows;
  const showDots = !isSingle && data.show_dots;

  return (
    <section
      aria-roledescription="carousel"
      aria-label="Homepage featured banners"
      tabIndex={0}
      onKeyDown={handleKeyDown}
      onMouseEnter={() => !isSingle && setHoverPaused(true)}
      onMouseLeave={() => !isSingle && setHoverPaused(false)}
      onTouchStart={handleTouchStart}
      onTouchEnd={handleTouchEnd}
      className="relative w-full overflow-hidden border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)]"
    >
      <div
        aria-live={isAutoPlaying ? 'off' : 'polite'}
        aria-atomic="false"
        className="relative aspect-[16/9] min-h-[220px] max-h-[540px] w-full sm:aspect-[21/9] lg:aspect-[16/5.5]"
      >
        {items.map((slide, idx) => {
          const active = idx === safeIndex;
          const hasTextOverlay = Boolean(slide.heading || slide.subtext || (slide.button_label && slide.button_link));
          return (
            <div
              key={slide.id}
              role="group"
              aria-roledescription="slide"
              aria-label={`Slide ${idx + 1} of ${count}`}
              aria-hidden={!active}
              className={`absolute inset-0 h-full w-full ${
                reducedMotion ? '' : 'transition-opacity duration-700 ease-in-out'
              } ${active ? 'z-10 opacity-100' : 'pointer-events-none z-0 opacity-0'}`}
            >
              <picture className="block h-full w-full">
                {slide.mobile_image_path && (
                  <source
                    media="(max-width: 767px)"
                    srcSet={slide.mobile_image_path}
                    type="image/webp"
                  />
                )}
                <img
                  src={slide.desktop_image_path}
                  alt={slide.alt_text || slide.heading || slide.title || 'Karnatik Organics promotion'}
                  loading={idx === 0 ? 'eager' : 'lazy'}
                  decoding="async"
                  className="h-full w-full object-cover object-center"
                />
              </picture>

              {hasTextOverlay && (
                <>
                  <div
                    aria-hidden="true"
                    className="pointer-events-none absolute inset-0 bg-gradient-to-r from-black/65 via-black/35 to-transparent"
                  />
                  <div className="absolute inset-0 mx-auto flex max-w-7xl items-center px-5 sm:px-10 lg:px-12">
                    <div className="max-w-xl text-white drop-shadow-sm">
                      {slide.heading && (
                        <h2 className="font-serif text-2xl font-bold leading-tight sm:text-4xl lg:text-5xl">
                          {slide.heading}
                        </h2>
                      )}
                      {slide.subtext && (
                        <p className="mt-2 line-clamp-3 text-xs leading-relaxed text-white/90 sm:mt-3 sm:text-base">
                          {slide.subtext}
                        </p>
                      )}
                      {slide.button_label && slide.button_link && (
                        <div className="mt-4 sm:mt-6">
                          {isExternalUrl(slide.button_link) ? (
                            <a
                              href={slide.button_link}
                              target="_blank"
                              rel="noopener noreferrer"
                              tabIndex={active ? 0 : -1}
                              className="inline-flex items-center rounded-full bg-[#FFFDF6] px-5 py-2.5 text-xs font-bold text-[#183D27] shadow-md transition-transform hover:scale-[1.02] sm:px-7 sm:text-sm"
                            >
                              {slide.button_label}
                            </a>
                          ) : (
                            <Link
                              to={slide.button_link}
                              tabIndex={active ? 0 : -1}
                              className="inline-flex items-center rounded-full bg-[#FFFDF6] px-5 py-2.5 text-xs font-bold text-[#183D27] shadow-md transition-transform hover:scale-[1.02] sm:px-7 sm:text-sm"
                            >
                              {slide.button_label}
                            </Link>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                </>
              )}
            </div>
          );
        })}
      </div>

      {showArrows && (
        <>
          <button
            type="button"
            onClick={goPrev}
            aria-label="Previous banner"
            className="absolute left-3 top-1/2 z-20 -translate-y-1/2 rounded-full bg-black/45 p-2 text-white backdrop-blur-sm transition-colors hover:bg-black/70 sm:left-4 sm:p-2.5"
          >
            <ChevronLeft className="h-5 w-5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={goNext}
            aria-label="Next banner"
            className="absolute right-3 top-1/2 z-20 -translate-y-1/2 rounded-full bg-black/45 p-2 text-white backdrop-blur-sm transition-colors hover:bg-black/70 sm:right-4 sm:p-2.5"
          >
            <ChevronRight className="h-5 w-5" aria-hidden="true" />
          </button>
        </>
      )}

      {!isSingle && (
        <div className="absolute bottom-3 left-0 right-0 z-20 flex items-center justify-center gap-3 px-4">
          {showDots && (
            <div className="flex items-center gap-2 rounded-full bg-black/35 px-3 py-1.5 backdrop-blur-sm">
              {items.map((slide, idx) => (
                <button
                  key={slide.id}
                  type="button"
                  onClick={() => setActiveIndex(idx)}
                  aria-label={`Go to banner ${idx + 1}`}
                  aria-current={idx === safeIndex ? 'true' : undefined}
                  className={`h-2.5 rounded-full transition-all ${
                    idx === safeIndex ? 'w-6 bg-[#FFFDF6]' : 'w-2.5 bg-white/55 hover:bg-white/80'
                  }`}
                />
              ))}
            </div>
          )}

          {!reducedMotion && (
            <button
              type="button"
              onClick={() => setPausedByUser((p) => !p)}
              aria-label={pausedByUser ? 'Play banner rotation' : 'Pause banner rotation'}
              aria-pressed={pausedByUser}
              className="rounded-full bg-black/45 p-1.5 text-white backdrop-blur-sm transition-colors hover:bg-black/70"
            >
              {pausedByUser ? (
                <Play className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <Pause className="h-3.5 w-3.5" aria-hidden="true" />
              )}
            </button>
          )}
        </div>
      )}
    </section>
  );
}
