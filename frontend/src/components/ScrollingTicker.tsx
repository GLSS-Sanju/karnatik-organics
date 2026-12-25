import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Copy, Pause, Play, Sparkles, Tag } from 'lucide-react';
import { useToast } from '../context/ToastContext';
import type { PublicTickerItem, PublicTickerPayload } from '../types';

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

export function ScrollingTicker({ data }: { data: PublicTickerPayload | null }) {
  const { showToast } = useToast();
  const reducedMotion = usePrefersReducedMotion();
  const [paused, setPaused] = useState(false);

  if (!data || !data.enabled || !data.items || data.items.length === 0) {
    return null;
  }

  const separator = data.separator || '•';
  const durationSeconds = Math.max(8, Math.min(120, data.speed_seconds || 28));
  const dirClass = data.direction === 'ltr' ? 'ko-ticker-ltr' : 'ko-ticker-rtl';
  // Ensure each half of the loop is always wider than ultrawide viewports (no blank gap)
  const repeatCount = Math.max(2, Math.ceil(14 / data.items.length));
  const repeatedCopies = Array.from({ length: repeatCount });

  const handleCopyCoupon = (code: string) => {
    if (navigator.clipboard?.writeText) {
      void navigator.clipboard.writeText(code);
    }
    showToast(`Coupon ${code} copied — paste it at Checkout!`, 'success');
  };

  const renderItem = (item: PublicTickerItem, keyPrefix: string) => {
    const k = `${keyPrefix}-${item.id}`;
    if (item.item_type === 'coupon' && item.coupon_code) {
      return (
        <span key={k} className="inline-flex shrink-0 items-center gap-3 px-4">
          <button
            type="button"
            onClick={() => handleCopyCoupon(item.coupon_code!)}
            title={`Click to copy coupon ${item.coupon_code}`}
            className="inline-flex items-center gap-1.5 rounded-full border border-[#C6A65B]/70 bg-white/10 px-2.5 py-0.5 text-[11px] font-semibold text-[#FFFDF6] transition-colors hover:bg-white/20 dark:border-[var(--brand-primary)]/60 dark:text-[var(--text-primary)]"
          >
            <Tag className="h-3 w-3 shrink-0" aria-hidden="true" />
            <span>{item.text}</span>
            <code className="rounded bg-black/25 px-1.5 py-0.5 font-mono text-[10px] font-bold tracking-wider">
              {item.coupon_code}
            </code>
            <Copy className="h-3 w-3 shrink-0 opacity-80" aria-hidden="true" />
          </button>
          <span aria-hidden="true" className="text-[#C6A65B]">
            {separator}
          </span>
        </span>
      );
    }

    if (item.item_type === 'offer') {
      const content = (
        <span className="inline-flex items-center gap-1.5 font-semibold">
          <Sparkles className="h-3.5 w-3.5 shrink-0 text-[#D4B46A]" aria-hidden="true" />
          <span>{item.text}</span>
        </span>
      );
      return (
        <span key={k} className="inline-flex shrink-0 items-center gap-3 px-4">
          {item.link_url ? (
            isExternalUrl(item.link_url) ? (
              <a
                href={item.link_url}
                target="_blank"
                rel="noopener noreferrer"
                className="hover:underline"
              >
                {content}
              </a>
            ) : (
              <Link to={item.link_url} className="hover:underline">
                {content}
              </Link>
            )
          ) : (
            content
          )}
          <span aria-hidden="true" className="text-[#C6A65B]">
            {separator}
          </span>
        </span>
      );
    }

    if (item.link_url) {
      return (
        <span key={k} className="inline-flex shrink-0 items-center gap-3 px-4">
          {isExternalUrl(item.link_url) ? (
            <a
              href={item.link_url}
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium underline-offset-2 hover:underline"
            >
              {item.text}
            </a>
          ) : (
            <Link to={item.link_url} className="font-medium underline-offset-2 hover:underline">
              {item.text}
            </Link>
          )}
          <span aria-hidden="true" className="text-[#C6A65B]">
            {separator}
          </span>
        </span>
      );
    }

    return (
      <span key={k} className="inline-flex shrink-0 items-center gap-3 px-4">
        <span className="font-medium">{item.text}</span>
        <span aria-hidden="true" className="text-[#C6A65B]">
          {separator}
        </span>
      </span>
    );
  };

  return (
    <div
      role="region"
      aria-label="Store announcements and offers"
      className={`ko-ticker-wrapper relative flex w-full select-none caret-transparent items-center overflow-hidden border-b border-[#C6A65B]/40 bg-[#183D27] py-2 text-xs text-[#FFFDF6] dark:border-[var(--border-subtle)] dark:bg-[#1B2B21] dark:text-[var(--text-primary)] ${
        paused ? 'ko-ticker-paused' : ''
      }`}
      style={{ ['--ko-ticker-duration' as string]: `${durationSeconds}s` } as React.CSSProperties}
    >
      <div className="min-w-0 flex-1 overflow-hidden">
        {reducedMotion ? (
          <div className="flex flex-wrap items-center justify-center gap-y-1.5 px-3 py-0.5">
            {data.items.map((item) => renderItem(item, 'static'))}
          </div>
        ) : (
          <div className={`ko-ticker-track items-center whitespace-nowrap ${dirClass}`}>
            <div className="flex shrink-0 items-center">
              {repeatedCopies.map((_, copyIdx) => (
                <div
                  key={`a-${copyIdx}`}
                  className="flex shrink-0 items-center"
                  aria-hidden={copyIdx > 0 ? 'true' : undefined}
                >
                  {data.items.map((item) => renderItem(item, `a-${copyIdx}`))}
                </div>
              ))}
            </div>
            <div className="flex shrink-0 items-center" aria-hidden="true">
              {repeatedCopies.map((_, copyIdx) => (
                <div key={`b-${copyIdx}`} className="flex shrink-0 items-center">
                  {data.items.map((item) => renderItem(item, `b-${copyIdx}`))}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {!reducedMotion && (
        <div className="relative z-10 flex shrink-0 items-center bg-[#183D27] pl-2.5 pr-2.5 before:pointer-events-none before:absolute before:-left-6 before:bottom-0 before:top-0 before:w-6 before:bg-gradient-to-l before:from-[#183D27] before:to-transparent dark:bg-[#1B2B21] dark:before:from-[#1B2B21] sm:pr-3.5">
          <button
            type="button"
            onClick={() => setPaused((p) => !p)}
            aria-label={paused ? 'Resume scrolling announcements' : 'Pause scrolling announcements'}
            aria-pressed={paused}
            className="shrink-0 rounded-full border border-white/30 bg-black/25 p-1.5 text-[#FFFDF6] transition-colors hover:bg-black/45"
          >
            {paused ? (
              <Play className="h-3 w-3" aria-hidden="true" />
            ) : (
              <Pause className="h-3 w-3" aria-hidden="true" />
            )}
          </button>
        </div>
      )}
    </div>
  );
}
