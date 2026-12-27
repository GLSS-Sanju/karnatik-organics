import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiFetch } from '../api/client';
import { useToast } from '../context/ToastContext';
import type {
  PageBlockData,
  ProductSummary,
  PublicBannersPayload,
} from '../types';
import { HeroBannerSlider } from './HeroBannerSlider';
import { ProductCard } from './ProductCard';
import { ScrollingTicker } from './ScrollingTicker';

function SafeLink({
  href,
  className,
  children,
}: {
  href: string;
  className: string;
  children: React.ReactNode;
}) {
  const isExternal = /^https?:\/\//i.test(href);
  if (isExternal) {
    return (
      <a href={href} target="_blank" rel="noopener noreferrer" className={className}>
        {children}
      </a>
    );
  }
  return (
    <Link to={href} className={className}>
      {children}
    </Link>
  );
}

function ProductGridSection({ block }: { block: PageBlockData }) {
  const [products, setProducts] = useState<ProductSummary[]>([]);
  const heading = String(block.heading || 'Featured Products');
  const categorySlug = typeof block.category_slug === 'string' ? block.category_slug : '';
  const onlyFeatured = Boolean(block.only_featured);
  const cols = Number(block.columns || 4);
  const productIds = Array.isArray(block.product_ids) ? block.product_ids.map(String) : [];

  useEffect(() => {
    let alive = true;
    const params = new URLSearchParams({ limit: '24' });
    if (categorySlug) params.set('category', categorySlug);
    if (onlyFeatured) params.set('featured', 'true');
    apiFetch<ProductSummary[]>(`/api/v1/products?${params.toString()}`)
      .then((rows) => {
        if (!alive) return;
        const list = Array.isArray(rows) ? rows : [];
        setProducts(
          productIds.length > 0 ? list.filter((p) => productIds.includes(p.id)) : list,
        );
      })
      .catch(() => {
        if (alive) setProducts([]);
      });
    return () => {
      alive = false;
    };
  }, [categorySlug, onlyFeatured, productIds.join(',')]);

  const gridClass =
    cols === 2
      ? 'grid-cols-1 sm:grid-cols-2'
      : cols === 3
        ? 'grid-cols-2 md:grid-cols-3'
        : cols === 5
          ? 'grid-cols-2 md:grid-cols-3 lg:grid-cols-5'
          : 'grid-cols-2 md:grid-cols-3 lg:grid-cols-4';

  return (
    <section className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      {heading && (
        <h2 className="mb-6 text-center font-serif text-3xl font-bold text-[var(--text-primary)]">
          {heading}
        </h2>
      )}
      {products.length === 0 ? (
        <p className="text-center text-sm text-[var(--text-muted)]">No products match this section yet.</p>
      ) : (
        <div className={`grid gap-4 sm:gap-5 ${gridClass}`}>
          {products.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      )}
    </section>
  );
}

function ContactFormSection({ block }: { block: PageBlockData }) {
  const { showToast } = useToast();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [subject, setSubject] = useState('Page Inquiry');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await apiFetch('/api/v1/public/contact', {
        method: 'POST',
        body: JSON.stringify({ name, email, phone: phone || undefined, subject, message }),
      });
      setName('');
      setEmail('');
      setPhone('');
      setMessage('');
      showToast('Thank you! Your message has been sent.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to send message.', 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="mx-auto max-w-2xl px-4 py-10 sm:px-6">
      <div className="card-surface p-6 sm:p-8">
        <h2 className="font-serif text-2xl font-bold">{String(block.heading || 'Get in Touch')}</h2>
        {typeof block.intro_text === 'string' && block.intro_text && (
          <p className="mt-1.5 text-sm text-[var(--text-muted)]">{block.intro_text}</p>
        )}
        <form onSubmit={handleSubmit} className="mt-5 space-y-3 text-sm">
          <div className="grid gap-3 sm:grid-cols-2">
            <input
              required
              placeholder="Your Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="input-field"
            />
            <input
              type="email"
              required
              placeholder="Email Address"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="input-field"
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <input
              placeholder="Phone (optional)"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="input-field"
            />
            <input
              required
              placeholder="Subject"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              className="input-field"
            />
          </div>
          <textarea
            required
            rows={4}
            minLength={5}
            placeholder="How can we help?"
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            className="input-field"
          />
          <button type="submit" disabled={busy} className="btn-primary">
            {busy ? 'Sending...' : 'Send Message'}
          </button>
        </form>
      </div>
    </section>
  );
}

/** Renders validated structured JSON blocks safely as React components (ZERO dangerouslySetInnerHTML). */
export function PageBlockRenderer({ blocks }: { blocks: PageBlockData[] }) {
  const [homepageBanners, setHomepageBanners] = useState<PublicBannersPayload | null>(null);
  const needsHomeBanners = blocks.some((b) => b.type === 'banner_slider' && b.use_homepage_banners !== false);

  useEffect(() => {
    if (!needsHomeBanners) return;
    apiFetch<PublicBannersPayload>('/api/v1/public/home-banners')
      .then((res) => setHomepageBanners(res))
      .catch(() => null);
  }, [needsHomeBanners]);

  return (
    <div className="space-y-2">
      {blocks.map((block) => {
        switch (block.type) {
          case 'banner_slider': {
            if (block.use_homepage_banners !== false) {
              return <HeroBannerSlider key={block.id} data={homepageBanners} />;
            }
            const slides = Array.isArray(block.slides) ? block.slides : [];
            const payload: PublicBannersPayload = {
              enabled: slides.length > 0,
              autoplay_seconds: Number(block.autoplay_seconds || 5),
              show_arrows: true,
              show_dots: true,
              items: slides.map((s: Record<string, unknown>, i: number) => ({
                id: `${block.id}-s${i}`,
                title: String(s.heading || ''),
                heading: typeof s.heading === 'string' ? s.heading : null,
                subtext: typeof s.subtext === 'string' ? s.subtext : null,
                button_label: typeof s.button_label === 'string' ? s.button_label : null,
                button_link: typeof s.button_link === 'string' ? s.button_link : null,
                desktop_image_path: String(s.image_url || ''),
                mobile_image_path: null,
                alt_text: String(s.alt_text || s.heading || 'Banner'),
                display_order: i,
              })),
            };
            return <HeroBannerSlider key={block.id} data={payload} />;
          }

          case 'heading_text': {
            const center = block.align === 'center';
            return (
              <section
                key={block.id}
                className={`mx-auto max-w-4xl px-4 py-10 sm:px-6 ${center ? 'text-center' : 'text-left'}`}
              >
                {typeof block.subheading === 'string' && block.subheading && (
                  <p className="text-xs font-bold uppercase tracking-widest text-[var(--accent-gold)]">
                    {block.subheading}
                  </p>
                )}
                {typeof block.heading === 'string' && block.heading && (
                  <h2 className="mt-1 font-serif text-3xl font-bold text-[var(--text-primary)] sm:text-4xl">
                    {block.heading}
                  </h2>
                )}
                {typeof block.body === 'string' && block.body && (
                  <p className="mt-4 whitespace-pre-line text-sm leading-relaxed text-[var(--text-muted)] sm:text-base">
                    {block.body}
                  </p>
                )}
                {typeof block.button_label === 'string' &&
                  block.button_label &&
                  typeof block.button_link === 'string' &&
                  block.button_link && (
                    <div className="mt-6">
                      <SafeLink href={block.button_link} className="btn-primary">
                        {block.button_label}
                      </SafeLink>
                    </div>
                  )}
              </section>
            );
          }

          case 'image': {
            const url = typeof block.image_url === 'string' ? block.image_url : '';
            if (!url) return null;
            const imgEl = (
              <img
                src={url}
                alt={String(block.alt_text || '')}
                loading="lazy"
                className="w-full rounded-2xl border border-[var(--border-subtle)] object-cover shadow-sm"
              />
            );
            return (
              <figure
                key={block.id}
                className={`mx-auto px-4 py-6 sm:px-6 ${
                  block.width_style === 'wide' ? 'max-w-7xl' : 'max-w-4xl'
                }`}
              >
                {typeof block.link_url === 'string' && block.link_url ? (
                  <SafeLink href={block.link_url} className="block">
                    {imgEl}
                  </SafeLink>
                ) : (
                  imgEl
                )}
                {typeof block.caption === 'string' && block.caption && (
                  <figcaption className="mt-2 text-center text-xs text-[var(--text-muted)]">
                    {block.caption}
                  </figcaption>
                )}
              </figure>
            );
          }

          case 'video': {
            const webm = typeof block.webm_path === 'string' ? block.webm_path : '';
            const mp4 = typeof block.mp4_path === 'string' ? block.mp4_path : '';
            if (!webm && !mp4) return null;
            return (
              <section key={block.id} className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
                {typeof block.title === 'string' && block.title && (
                  <h3 className="mb-3 font-serif text-xl font-bold">{block.title}</h3>
                )}
                <video
                  controls
                  playsInline
                  preload="metadata"
                  muted={Boolean(block.autoplay_muted)}
                  autoPlay={Boolean(block.autoplay_muted)}
                  loop={Boolean(block.autoplay_muted)}
                  poster={typeof block.poster_path === 'string' ? block.poster_path : undefined}
                  className="w-full rounded-2xl border border-[var(--border-subtle)] bg-black shadow-sm"
                >
                  {webm && <source src={webm} type="video/webm" />}
                  {mp4 && <source src={mp4} type="video/mp4" />}
                </video>
              </section>
            );
          }

          case 'product_grid':
            return <ProductGridSection key={block.id} block={block} />;

          case 'offer_strip':
            return (
              <section key={block.id} className="bg-[var(--brand-primary)] px-4 py-6 text-white">
                <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4">
                  <div>
                    {typeof block.discount_label === 'string' && block.discount_label && (
                      <span className="mr-2 rounded-full bg-[var(--accent-gold)] px-2.5 py-0.5 text-[11px] font-bold text-[#9C2220]">
                        {block.discount_label}
                      </span>
                    )}
                    <strong className="font-serif text-lg sm:text-xl">
                      {String(block.heading || 'Special Offer')}
                    </strong>
                    {typeof block.highlight_text === 'string' && block.highlight_text && (
                      <p className="mt-1 text-xs text-white/85 sm:text-sm">{block.highlight_text}</p>
                    )}
                  </div>
                  {typeof block.button_label === 'string' &&
                    block.button_label &&
                    typeof block.button_link === 'string' &&
                    block.button_link && (
                      <SafeLink
                        href={block.button_link}
                        className="rounded-full bg-[#FFFDF6] px-5 py-2 text-xs font-bold text-[#9C2220] shadow-sm hover:opacity-90"
                      >
                        {block.button_label}
                      </SafeLink>
                    )}
                </div>
              </section>
            );

          case 'scrolling_strip': {
            const rawItems = Array.isArray(block.items) ? block.items : [];
            if (rawItems.length === 0) return null;
            return (
              <ScrollingTicker
                key={block.id}
                data={{
                  enabled: true,
                  direction: block.direction === 'ltr' ? 'ltr' : 'rtl',
                  speed_seconds: Number(block.speed_seconds || 28),
                  separator: String(block.separator || '•'),
                  items: rawItems.map((txt, i) => ({
                    id: `${block.id}-t${i}`,
                    item_type: 'text' as const,
                    text: String(txt),
                    link_url: null,
                    coupon_code: null,
                    discount_label: null,
                  })),
                }}
              />
            );
          }

          case 'faq': {
            const qaItems = Array.isArray(block.items) ? block.items : [];
            return (
              <section key={block.id} className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
                <h2 className="mb-6 text-center font-serif text-3xl font-bold">
                  {String(block.heading || 'Frequently Asked Questions')}
                </h2>
                <div className="space-y-2.5">
                  {qaItems.map((qa: Record<string, unknown>, idx: number) => (
                    <details
                      key={`${block.id}-q${idx}`}
                      className="card-surface group p-4 text-sm"
                    >
                      <summary className="cursor-pointer font-semibold text-[var(--text-primary)]">
                        {String(qa.question || '')}
                      </summary>
                      <p className="mt-2.5 text-xs leading-relaxed text-[var(--text-muted)] sm:text-sm">
                        {String(qa.answer || '')}
                      </p>
                    </details>
                  ))}
                </div>
              </section>
            );
          }

          case 'contact_form':
            return <ContactFormSection key={block.id} block={block} />;

          default:
            return null;
        }
      })}
    </div>
  );
}
