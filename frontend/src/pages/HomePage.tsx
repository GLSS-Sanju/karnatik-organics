import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  Award,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Droplets,
  HeartHandshake,
  Leaf,
  PackageCheck,
  Phone,
  Quote,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Sprout,
  Star,
  Tag,
  X,
} from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { Accordion } from '../components/Accordion';
import { BotanicalCornerBranch, BotanicalSprig } from '../components/BotanicalOrnaments';
import { HeroBannerSlider } from '../components/HeroBannerSlider';
import { ProductCard } from '../components/ProductCard';
import { QualityBadgesStrip } from '../components/QualityBadgesStrip';
import { ScrollingTicker } from '../components/ScrollingTicker';
import { SEOHead } from '../components/SEOHead';
import { VideoRow } from '../components/VideoRow';
import { useCustomerAuth } from '../context/AuthContext';
import { useStoreInfo } from '../context/StoreContext';
import { useToast } from '../context/ToastContext';
import { loadSecureCache, saveSecureCache } from '../utils/secureCache';
import type {
  ProductDetail,
  ProductReview,
  ProductSummary,
  PromotedOffer,
  PublicBannersPayload,
  PublicTickerPayload,
  PublicVideosPayload,
} from '../types';

const COLLECTION_ORDER = ['coconut', 'lavender', 'marine', 'rose', 'lemon'];
const HIGH_PRIORITY_IMG_ATTRS = { fetchpriority: 'high' } as Record<string, string>;

function sortCuratedSoaps(items: ProductSummary[]): ProductSummary[] {
  return [...items].sort((a, b) => {
    const ka = `${a.slug} ${a.name}`.toLowerCase();
    const kb = `${b.slug} ${b.name}`.toLowerCase();
    const ia = COLLECTION_ORDER.findIndex((k) => ka.includes(k));
    const ib = COLLECTION_ORDER.findIndex((k) => kb.includes(k));
    const rankA = ia === -1 ? 99 : ia;
    const rankB = ib === -1 ? 99 : ib;
    return rankA - rankB;
  });
}

const HOME_FAQS = [
  {
    question: 'Are Karnatik Organics soaps made with natural ingredients?',
    answer:
      'Yes. Our bars are crafted in small batches from thoughtfully selected oils, butters, mineral clays, rice water, and botanical ingredients—never premade soap bases. Verified per-product ingredient lists are published directly on each soap page.',
  },
  {
    question: 'Which soap is best for sensitive skin?',
    answer:
      'All our bars are free from parabens and sulfates and formulated for gentle cleansing. Many customers prefer Coconut Radiance (made with coconut, palm, castor, safflower oils, virgin coconut oil, and kaolin clay) or French Rose (labelled for dry skin). For sensitive skin, we recommend patch-testing on a small area first.',
  },
  {
    question: 'Do your soaps contain synthetic fragrances?',
    answer:
      'Our formulations focus on real oils, butters, mineral clays, and botanical ingredients such as lemon zest and lavender rather than premade soap bases. Complete, team-verified ingredient disclosures are shown on each individual product page before you order.',
  },
  {
    question: 'How should I store soaps for longer life?',
    answer:
      'Keep your bar on a well-drained soap dish away from direct standing water after each wash, and store unused bars in a cool, dry place.',
  },
];

const WHY_CHOOSE_FEATURES = [
  {
    Icon: Droplets,
    title: 'Cold-Pressed Oils',
    desc: 'Thoughtfully selected cold-pressed oils.',
  },
  {
    Icon: Sparkles,
    title: 'Small-Batch Control',
    desc: 'Careful curing & personal quality checks.',
  },
  {
    Icon: HeartHandshake,
    title: 'Gentle Cleansing',
    desc: 'Soft lather that supports comfort.',
  },
  {
    Icon: Leaf,
    title: 'Clean Formulation',
    desc: 'Free from parabens & sulfates.',
  },
  {
    Icon: CheckCircle2,
    title: 'Real Oils & Butters',
    desc: 'Never premade soap bases.',
  },
];

const TRUST_HIGHLIGHTS = [
  { Icon: Leaf, label: 'Natural Botanicals' },
  { Icon: Award, label: 'Handmade with Care' },
  { Icon: ShieldCheck, label: 'Paraben & Sulfate Free' },
  { Icon: Sprout, label: 'No Premade Soap Bases' },
  { Icon: PackageCheck, label: '100g Small-Batch Bars' },
];

export function HomePage() {
  const { storeInfo } = useStoreInfo();
  const { customer } = useCustomerAuth();
  const { showToast } = useToast();
  const [featured, setFeatured] = useState<ProductSummary[]>([]);
  const [bestsellers, setBestsellers] = useState<ProductSummary[]>([]);
  const [offers, setOffers] = useState<PromotedOffer[]>([]);
  const [bannersData, setBannersData] = useState<PublicBannersPayload | null>(null);
  const [tickerData, setTickerData] = useState<PublicTickerPayload | null>(null);
  const [videosData, setVideosData] = useState<PublicVideosPayload | null>(null);
  const [buyAgain, setBuyAgain] = useState<ProductSummary[]>([]);
  const [showWelcomeBar, setShowWelcomeBar] = useState<boolean>(true);
  const [verifiedReviews, setVerifiedReviews] = useState<
    Array<{ review: ProductReview; productName: string; productSlug: string }>
  >([]);
  const [reviewIdx, setReviewIdx] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const fetchHomeProducts = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [feat, best] = await Promise.all([
        apiFetch<ProductSummary[]>('/api/v1/products?featured=true'),
        apiFetch<ProductSummary[]>('/api/v1/products?bestseller=true'),
      ]);
      const featList = Array.isArray(feat) ? feat : [];
      const bestList = Array.isArray(best) ? best : [];
      const sortedFeat = sortCuratedSoaps(featList);
      setFeatured(sortedFeat);
      setBestsellers(bestList);
      setLoading(false);

      if (sortedFeat.length > 0) {
        void apiFetch<ProductDetail>(
          `/api/v1/products/${encodeURIComponent(sortedFeat[0].slug)}`,
        )
          .then((detail) => {
            if (detail.reviews && detail.reviews.length > 0) {
              setVerifiedReviews(
                detail.reviews.slice(0, 4).map((review) => ({
                  review,
                  productName: detail.name,
                  productSlug: detail.slug,
                })),
              );
              setReviewIdx(0);
            } else {
              setVerifiedReviews([]);
            }
          })
          .catch(() => {
            setVerifiedReviews([]);
          });
      }
    } catch (err) {
      setLoadError(
        err instanceof Error
          ? err.message
          : 'Unable to load products right now. Please try again.',
      );
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchHomeProducts();
  }, [fetchHomeProducts]);

  useEffect(() => {
    void loadSecureCache<boolean>('ko_welcome_dismissed', false).then((dismissed) => {
      if (dismissed === true) setShowWelcomeBar(false);
    });
    apiFetch<PromotedOffer[]>('/api/v1/public/offers')
      .then((rows) => setOffers(Array.isArray(rows) ? rows : []))
      .catch(() => setOffers([]));
    apiFetch<PublicBannersPayload>('/api/v1/public/home-banners')
      .then((res) => setBannersData(res))
      .catch(() => setBannersData(null));
    apiFetch<PublicTickerPayload>('/api/v1/public/ticker')
      .then((res) => setTickerData(res))
      .catch(() => setTickerData(null));
    apiFetch<PublicVideosPayload>('/api/v1/public/home-videos')
      .then((res) => setVideosData(res))
      .catch(() => setVideosData(null));
  }, []);

  useEffect(() => {
    if (!customer) {
      setBuyAgain([]);
      return;
    }
    apiFetch<ProductSummary[]>('/api/v1/account/buy-again')
      .then((rows) => setBuyAgain(Array.isArray(rows) ? rows : []))
      .catch(() => setBuyAgain([]));
  }, [customer]);

  const dismissWelcome = () => {
    setShowWelcomeBar(false);
    void saveSecureCache('ko_welcome_dismissed', true);
  };

  const handleCopyCoupon = (code: string) => {
    if (navigator.clipboard?.writeText) {
      void navigator.clipboard.writeText(code);
    }
    showToast(`Coupon ${code} copied — apply it at Checkout!`, 'success');
  };

  const siteOrigin =
    typeof window !== 'undefined' && window.location?.origin
      ? window.location.origin
      : 'http://localhost:5173';

  const homeSchemas = [
    {
      '@context': 'https://schema.org',
      '@type': 'Organization',
      name: storeInfo.business_name,
      url: siteOrigin,
      logo: `${siteOrigin}/images/brand/logo.png`,
      ...(storeInfo.business_email ? { email: storeInfo.business_email } : {}),
      ...(storeInfo.business_phone ? { telephone: storeInfo.business_phone } : {}),
      address: {
        '@type': 'PostalAddress',
        addressRegion: 'Karnataka',
        addressCountry: 'IN',
        streetAddress: storeInfo.business_address || 'Karnataka, India',
      },
    },
    {
      '@context': 'https://schema.org',
      '@type': 'WebSite',
      name: storeInfo.business_name,
      url: siteOrigin,
      potentialAction: {
        '@type': 'SearchAction',
        target: `${siteOrigin}/shop?search={search_term_string}`,
        'query-input': 'required name=search_term_string',
      },
    },
    {
      '@context': 'https://schema.org',
      '@type': 'FAQPage',
      mainEntity: HOME_FAQS.map((item) => ({
        '@type': 'Question',
        name: item.question,
        acceptedAnswer: {
          '@type': 'Answer',
          text: item.answer,
        },
      })),
    },
  ];

  return (
    <>
      <SEOHead
        title="Karnatik Organics — Feel the real. Be the real."
        description="Give your skin the real soap. Nature in every bar. A ritual in every day. Small-batch handmade soaps crafted in Karnataka with coconut oil, rich butters, mineral clays, and botanicals."
        canonicalPath="/"
        ogImage="/images/brand/og-preview.jpg"
        ogImageAlt="Karnatik Organics small-batch handmade soap collection crafted in Karnataka, India"
        structuredData={homeSchemas}
      />

      {showWelcomeBar && (
        <div className="border-b border-[#DDD6C3] bg-[#FFFDF6] px-4 py-2.5 text-xs text-[#183D27] dark:border-[var(--border-subtle)] dark:bg-[var(--bg-subtle)] dark:text-[var(--text-primary)]">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 sm:px-6 lg:px-8">
            <p className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-[#183D27] px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-[#FFFDF6]">
                Getting Started
              </span>
              <span>
                1. Pick a soap by skin concern &bull; 2. Apply festival offer coupons &bull; 3.
                Verify PIN/GPS &amp; track live delivery stages.
              </span>
              <Link to="/shop" className="font-semibold underline">
                Browse Soaps
              </Link>
              {!customer && (
                <Link to="/register" className="font-semibold underline">
                  Create Account
                </Link>
              )}
            </p>
            <button
              type="button"
              onClick={dismissWelcome}
              aria-label="Dismiss welcome guide"
              className="rounded p-1 text-[var(--text-muted)] hover:bg-black/5"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* Auto-changing Banner Slider (hidden when switched off or empty) */}
      <HeroBannerSlider data={bannersData} />

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-[var(--border-subtle)] bg-[#F8F5EB] dark:bg-[var(--bg-primary)]">
        {/* Sunlit botanical foliage & chamomile backdrop */}
        <picture>
          <source srcSet="/images/brand/hero-botanical-backdrop.webp" type="image/webp" />
          <img
            src="/images/brand/hero-botanical-backdrop.jpg"
            alt=""
            aria-hidden="true"
            width={1280}
            height={720}
            {...HIGH_PRIORITY_IMG_ATTRS}
            decoding="async"
            className="pointer-events-none absolute inset-0 h-full w-full object-cover object-right opacity-90 transition-all duration-300 dark:opacity-65 dark:brightness-[0.42] dark:contrast-125 dark:saturate-90"
          />
        </picture>
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-gradient-to-r from-[#F8F5EB] via-[#F8F5EB]/92 to-[#F8F5EB]/25 dark:from-[#111914]/92 dark:via-[#111914]/72 dark:to-[#111914]/30"
        />
        <BotanicalCornerBranch
          flip
          className="absolute -left-4 -top-4 h-32 w-40 opacity-35 dark:opacity-50 sm:h-40 sm:w-48"
        />

        <div className="relative mx-auto grid max-w-7xl items-center gap-8 px-4 py-12 sm:px-6 lg:grid-cols-12 lg:px-8 lg:py-16">
          <div className="animate-fade-up lg:col-span-5">
            <div className="mb-2 flex items-center gap-2">
              <BotanicalSprig className="h-5 w-12" />
              <span className="text-xs font-semibold uppercase tracking-widest text-[#214B32] dark:text-[var(--brand-primary)]">
                Feel the real. Be the real.
              </span>
            </div>

            <h1 className="font-serif text-4xl font-bold leading-[1.1] text-[#183D27] dark:text-[var(--text-primary)] sm:text-5xl lg:text-[3.35rem]">
              Give Your Skin
              <br />
              The Real Soap.
            </h1>

            <p className="mt-4 max-w-md text-base leading-relaxed text-[var(--text-muted)]">
              Handmade in small batches with thoughtfully chosen ingredients, our organic soaps
              nourish your skin naturally.
            </p>

            <div className="mt-7 flex flex-wrap items-center gap-4">
              <Link
                to="/shop"
                className="inline-flex items-center gap-2 rounded-full bg-[#183D27] px-7 py-3 text-sm font-semibold text-[#FFFDF6] shadow-md ring-1 ring-[#C6A65B]/40 transition-all hover:-translate-y-0.5 hover:bg-[#214B32] dark:bg-[var(--brand-primary)] dark:text-slate-950"
              >
                Shop Now
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                to="/ingredients"
                className="text-sm font-semibold text-[#183D27] underline decoration-[#A8B99A] decoration-2 underline-offset-4 transition-colors hover:text-[#214B32] dark:text-[var(--brand-primary)]"
              >
                Explore Ingredients
              </Link>
            </div>
          </div>

          <div className="animate-fade-up-delayed relative lg:col-span-7">
            <div className="relative mx-auto max-w-2xl pt-2 sm:pt-4 dark:rounded-3xl dark:bg-[#F8F5EB]/92 dark:p-3 dark:ring-1 dark:ring-[#C6A65B]/35 dark:shadow-2xl">
              <picture>
                <source srcSet="/images/products/collection-banner.webp" type="image/webp" />
                <img
                  src="/images/products/collection-banner.png"
                  alt="Karnatik Organic Cosmetics handmade soap collection: Lemon Fresh, Marine Green, French Rose, Coconut Radiance, and Lavender Meadow 100g bars"
                  width={768}
                  height={384}
                  {...HIGH_PRIORITY_IMG_ATTRS}
                  decoding="async"
                  className="relative z-10 w-full object-contain mix-blend-multiply drop-shadow-lg dark:mix-blend-normal"
                />
              </picture>
            </div>
          </div>
        </div>
      </section>

      {/* Seamless Scrolling Announcement / Offer / Coupon Ticker (between Hero and Collection) */}
      <ScrollingTicker data={tickerData} />

      {/* Featured Products — Our Curated Collection */}
      <section className="mx-auto max-w-7xl px-4 pb-8 pt-12 sm:px-6 lg:px-8">
        <div className="text-center">
          <BotanicalSprig className="mx-auto mb-1 h-5 w-11" />
          <h2 className="font-serif text-3xl font-bold text-[#183D27] dark:text-[var(--text-primary)] sm:text-4xl">
            Our Curated Collection
          </h2>
          <p className="mt-1 text-sm text-[var(--text-muted)]">Nature&apos;s best, for your skin</p>
        </div>

        {loading ? (
          <div className="mt-8 grid grid-cols-2 gap-3 sm:gap-5 md:grid-cols-3 lg:grid-cols-5">
            {[1, 2, 3, 4, 5].map((n) => (
              <div key={n} className="card-surface h-80 animate-pulse bg-[var(--bg-subtle)]" />
            ))}
          </div>
        ) : loadError ? (
          <div
            role="alert"
            className="card-surface mt-8 flex flex-col items-center justify-between gap-4 border-red-200 bg-red-50/70 p-6 text-center dark:border-red-900/50 dark:bg-red-950/30 sm:flex-row sm:text-left"
          >
            <div className="flex items-start gap-3">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-[var(--status-danger)]" />
              <div>
                <h3 className="text-sm font-bold text-[var(--text-primary)]">
                  Could not load featured soaps
                </h3>
                <p className="mt-0.5 text-xs text-[var(--text-muted)]">{loadError}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => void fetchHomeProducts()}
              className="btn-secondary shrink-0 px-4 py-2 text-xs"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Retry
            </button>
          </div>
        ) : featured.length === 0 ? (
          <div className="card-surface mt-8 p-8 text-center text-sm text-[var(--text-muted)]">
            No featured soaps are active yet. Administrators can publish items from the Admin Console.
          </div>
        ) : (
          <div className="mt-8 grid grid-cols-2 gap-3 sm:gap-5 md:grid-cols-3 lg:grid-cols-5">
            {featured.slice(0, 5).map((prod) => (
              <ProductCard key={prod.id} product={prod} />
            ))}
          </div>
        )}
      </section>

      {/* Promoted Deals & Festival Offers */}
      {offers.length > 0 && (
        <section aria-labelledby="deals-heading" className="mx-auto max-w-7xl px-4 py-4 sm:px-6 lg:px-8">
          <div className="rounded-2xl border border-[#C6A65B]/45 bg-[#FFFDF6] p-5 shadow-xs dark:border-[var(--border-subtle)] dark:bg-[var(--bg-surface)]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Tag className="h-5 w-5 text-[#183D27] dark:text-[var(--brand-primary)]" />
                <h2 id="deals-heading" className="font-serif text-xl font-bold text-[#183D27] dark:text-[var(--text-primary)]">
                  Deals &amp; Festival Offers
                </h2>
              </div>
              <Link to="/shop" className="text-xs font-semibold text-[#183D27] underline dark:text-[var(--brand-primary)]">
                Apply at Checkout &rarr;
              </Link>
            </div>
            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {offers.map((offer) => (
                <div
                  key={offer.code}
                  className="flex items-center justify-between gap-3 rounded-xl border border-dashed border-[#C6A65B] bg-[#F8F5EB]/70 px-4 py-3 text-xs dark:bg-[var(--bg-subtle)]"
                >
                  <div>
                    <p className="font-mono text-sm font-bold tracking-wider text-[#183D27] dark:text-[var(--brand-primary)]">
                      {offer.code}
                    </p>
                    <p className="mt-0.5 font-medium text-[var(--text-primary)]">
                      {offer.discount_mode === 'lucky_range'
                        ? `Lucky ${offer.lucky_min_percent}%–${offer.lucky_max_percent}% Off`
                        : `${offer.discount_percent}% Off`}{' '}
                      &bull; {offer.description}
                    </p>
                    <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
                      Min order {formatInr(offer.min_order_inr)}
                      {offer.slots_remaining !== null && ` • ${offer.slots_remaining} claims left`}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleCopyCoupon(offer.code)}
                    className="btn-outline shrink-0 px-3 py-1.5 text-[11px]"
                  >
                    Copy Code
                  </button>
                </div>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* Buy Again (Signed-in Repeat Customers) */}
      {customer && buyAgain.length > 0 && (
        <section aria-labelledby="buy-again-heading" className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between">
            <h2 id="buy-again-heading" className="font-serif text-2xl font-bold text-[#183D27] dark:text-[var(--text-primary)]">
              Buy Again
            </h2>
            <Link to="/account" className="text-xs font-semibold text-[#183D27] underline dark:text-[var(--brand-primary)]">
              View Past Orders
            </Link>
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3 sm:gap-5 md:grid-cols-3 lg:grid-cols-5">
            {buyAgain.slice(0, 5).map((prod) => (
              <ProductCard key={prod.id} product={prod} />
            ))}
          </div>
        </section>
      )}

      {/* Why Choose Us — Sleek Horizontal 5-Pillar Strip */}
      <section aria-labelledby="why-choose-heading" className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
        <div className="rounded-2xl border border-[#DDD6C3] bg-[#EAE5D2] px-4 py-5 shadow-xs dark:border-[var(--border-subtle)] dark:bg-[var(--bg-subtle)] sm:px-6">
          <h2
            id="why-choose-heading"
            className="mb-4 text-center font-serif text-xl font-bold text-[#183D27] dark:text-[var(--text-primary)] sm:text-2xl"
          >
            Why Choose Karnatik Organics?
          </h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5 lg:divide-x lg:divide-[#CFC8AF] dark:lg:divide-[var(--border-subtle)]">
            {WHY_CHOOSE_FEATURES.map(({ Icon, title, desc }) => (
              <div
                key={title}
                className="group flex items-center gap-3 px-2 lg:justify-center"
                title={desc}
              >
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-[#5F7D4C]/45 bg-[#FFFDF6]/80 text-[#183D27] transition-colors group-hover:bg-[#183D27] group-hover:text-[#FFFDF6] dark:bg-[var(--bg-surface)] dark:text-[var(--brand-primary)]">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </div>
                <div>
                  <h3 className="font-serif text-sm font-bold leading-snug text-[#183D27] dark:text-[var(--text-primary)]">
                    {title}
                  </h3>
                  <p className="mt-0.5 text-[11px] leading-tight text-[var(--text-muted)] lg:hidden xl:block">
                    {desc}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Best Sellers (when enabled) */}
      {bestsellers.length > 0 && (
        <section className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-widest text-[var(--accent-earth)]">
                Popular Choices
              </p>
              <h2 className="mt-1 font-serif text-2xl font-bold text-[#183D27] dark:text-[var(--text-primary)] sm:text-3xl">
                Best-Selling Soaps
              </h2>
            </div>
            <Link
              to="/shop"
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#183D27] hover:underline dark:text-[var(--brand-primary)]"
            >
              View All Soaps
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
          <div className="mt-5 grid grid-cols-2 gap-3 sm:gap-5 md:grid-cols-3">
            {bestsellers.slice(0, 3).map((prod) => (
              <ProductCard key={prod.id} product={prod} />
            ))}
          </div>
        </section>
      )}

      {/* Brand Story & Customer Feedback Editorial Split */}
      <section className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="grid items-center gap-8 lg:grid-cols-12">
          <div className="grid items-center gap-6 sm:grid-cols-12 lg:col-span-7">
            <div className="relative overflow-hidden rounded-2xl border border-[#DDD6C3] bg-[#F4EDE1] shadow-md dark:border-[var(--border-subtle)] sm:col-span-6">
              <picture>
                <source srcSet="/images/brand/botanical-craft.webp" type="image/webp" />
                <img
                  src="/images/brand/botanical-craft.jpg"
                  alt="Golden cold-pressed coconut oil bottle beside fresh coconut, lavender sprigs, rose petals, and lemon zest used in Karnatik Organics small-batch soap making"
                  width={960}
                  height={720}
                  loading="lazy"
                  decoding="async"
                  className="aspect-[4/3] h-full w-full object-cover transition-transform duration-500 hover:scale-105"
                />
              </picture>
            </div>

            <div className="sm:col-span-6">
              <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#214B32] dark:text-[var(--accent-earth)]">
                <BotanicalSprig className="h-4 w-8" />
                <span>Our Story</span>
              </div>
              <h2 className="mt-1 font-serif text-3xl font-bold text-[#183D27] dark:text-[var(--text-primary)]">
                Pure Care, Naturally
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-[var(--text-muted)]">
                At Karnatik Organics, we follow traditional small-batch soap-making from cold-pressed
                coconut oil, rich butters, clays, and botanicals—never premade soap bases. Every bar
                is handcrafted in Karnataka with complete transparency on weight and ingredients.
              </p>
              <div className="mt-5 flex flex-wrap gap-3">
                <Link
                  to="/about"
                  className="inline-flex items-center gap-2 rounded-full bg-[#183D27] px-6 py-2.5 text-xs font-semibold text-[#FFFDF6] shadow-sm transition-all hover:bg-[#214B32] dark:bg-[var(--brand-primary)] dark:text-slate-950"
                >
                  Know More
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </div>
            </div>
          </div>

          <div className="relative overflow-hidden rounded-2xl border border-[#DDD6C3] bg-[#FFFDF6] p-7 text-center shadow-sm dark:border-[var(--border-subtle)] dark:bg-[var(--bg-surface)] lg:col-span-5">
            <BotanicalCornerBranch className="absolute -right-2 -top-2 h-28 w-32 opacity-75 dark:opacity-55" />

            <Quote className="mx-auto h-7 w-7 text-[#183D27]/75 dark:text-[var(--brand-primary)]" aria-hidden="true" />
            <h3 className="mt-2 font-serif text-lg font-bold text-[#183D27] dark:text-[var(--text-primary)]">
              Customer Voices
            </h3>

            {verifiedReviews.length > 0 ? (
              <div className="mt-3">
                <div className="flex items-center justify-center gap-1 text-[#C6A65B]">
                  {Array.from({ length: verifiedReviews[reviewIdx].review.rating }).map((_, idx) => (
                    <Star key={idx} className="h-4 w-4 fill-current" />
                  ))}
                </div>
                <blockquote className="mt-3 font-serif text-base italic leading-relaxed text-[var(--text-primary)]">
                  &ldquo;{verifiedReviews[reviewIdx].review.comment}&rdquo;
                </blockquote>
                <p className="mt-3 text-sm font-bold text-[#183D27] dark:text-[var(--brand-primary)]">
                  {verifiedReviews[reviewIdx].review.reviewer_name}
                </p>
                <p className="text-xs text-[var(--text-muted)]">
                  Verified Customer ·{' '}
                  <Link
                    to={`/products/${verifiedReviews[reviewIdx].productSlug}`}
                    className="underline"
                  >
                    {verifiedReviews[reviewIdx].productName}
                  </Link>
                </p>
                {verifiedReviews.length > 1 && (
                  <div className="mt-4 flex items-center justify-center gap-4">
                    <button
                      type="button"
                      aria-label="Previous customer review"
                      onClick={() =>
                        setReviewIdx((i) => (i - 1 + verifiedReviews.length) % verifiedReviews.length)
                      }
                      className="rounded-full border border-[var(--border-subtle)] p-1.5 hover:bg-[var(--bg-subtle)]"
                    >
                      <ChevronLeft className="h-4 w-4" />
                    </button>
                    <div className="flex gap-1.5">
                      {verifiedReviews.map((_, i) => (
                        <span
                          key={i}
                          className={`h-2 w-2 rounded-full ${
                            i === reviewIdx ? 'bg-[#183D27]' : 'bg-[#DDD6C3]'
                          }`}
                        />
                      ))}
                    </div>
                    <button
                      type="button"
                      aria-label="Next customer review"
                      onClick={() => setReviewIdx((i) => (i + 1) % verifiedReviews.length)}
                      className="rounded-full border border-[var(--border-subtle)] p-1.5 hover:bg-[var(--bg-subtle)]"
                    >
                      <ChevronRight className="h-4 w-4" />
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <div className="mt-3">
                <blockquote className="font-serif text-base italic leading-relaxed text-[var(--text-primary)]">
                  &ldquo;Only verified customer reviews submitted directly on our product pages appear
                  here—never fabricated testimonials.&rdquo;
                </blockquote>
                <p className="mt-3 text-sm font-bold text-[#183D27] dark:text-[var(--brand-primary)]">
                  Honest Customer Voices
                </p>
                <p className="text-xs text-[var(--text-muted)]">Karnatik Organics Transparency Policy</p>
                <Link
                  to="/shop"
                  className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[#183D27] underline hover:text-[#214B32] dark:text-[var(--brand-primary)]"
                >
                  Read or Write a Product Review
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Auto-playing Video Row (hidden when switched off or no ready videos) */}
      <VideoRow data={videosData} />

      {/* FAQs Split Section */}
      <section className="relative mx-auto max-w-7xl overflow-hidden px-4 py-12 sm:px-6 lg:px-8">
        <BotanicalCornerBranch
          flip
          className="absolute -bottom-4 -left-4 h-36 w-44 rotate-180 opacity-60 dark:opacity-50"
        />
        <div className="relative grid items-center gap-8 lg:grid-cols-12">
          <div className="text-center lg:col-span-4 lg:text-left">
            <BotanicalSprig className="mb-2 h-6 w-12 opacity-80" />
            <p className="font-serif text-2xl italic leading-snug text-[#183D27] dark:text-[var(--brand-primary)] sm:text-3xl">
              Natural Care
              <br />
              for a Healthier You
            </p>
            <p className="mt-3 text-xs text-[var(--text-muted)]">
              Verified details on our small-batch process, oils, botanicals, and soap storage.
            </p>
            {storeInfo.business_phone && (
              <div className="mt-4 flex justify-center lg:justify-start">
                <a
                  href={`tel:${storeInfo.business_phone.replace(/[^+\d]/g, '')}`}
                  className="inline-flex items-center gap-2 rounded-full border border-[#183D27]/25 bg-[#FFFDF6] px-4 py-2 text-xs font-semibold text-[#183D27] shadow-xs transition-colors hover:bg-[#183D27] hover:text-[#FFFDF6] dark:border-[var(--border-subtle)] dark:bg-[var(--bg-surface)] dark:text-[var(--brand-primary)]"
                >
                  <Phone className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Call Us · {storeInfo.business_phone}</span>
                </a>
              </div>
            )}
          </div>
          <div className="lg:col-span-8">
            <div className="mb-5 flex items-center justify-center gap-2 lg:justify-start">
              <BotanicalSprig className="h-5 w-10" />
              <h2 className="font-serif text-3xl font-bold text-[#183D27] dark:text-[var(--text-primary)]">
                Frequently Asked Questions
              </h2>
            </div>
            <Accordion items={HOME_FAQS} />
          </div>
        </div>
      </section>

      {/* Horizontal Trust Highlights & Genuine Badges Strip */}
      <section
        aria-label="Product Quality Standards"
        className="mx-auto max-w-7xl space-y-5 px-4 pb-8 pt-2 sm:px-6 lg:px-8"
      >
        <div className="grid grid-cols-2 gap-3 rounded-2xl border border-[#DDD6C3] bg-[#EAE5D2] px-4 py-5 dark:border-[var(--border-subtle)] dark:bg-[var(--bg-subtle)] sm:grid-cols-5 sm:divide-x sm:divide-[#CFC8AF] dark:sm:divide-[var(--border-subtle)]">
          {TRUST_HIGHLIGHTS.map(({ Icon, label }) => (
            <div key={label} className="flex items-center justify-center gap-2.5 px-2 py-1 text-left">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-[#5F7D4C]/50 bg-[#FFFDF6] text-[#183D27] dark:bg-[var(--bg-surface)] dark:text-[var(--brand-primary)]">
                <Icon className="h-4 w-4" aria-hidden="true" />
              </span>
              <span className="text-xs font-semibold leading-tight text-[#183D27] dark:text-[var(--text-primary)]">
                {label}
              </span>
            </div>
          ))}
        </div>
        <QualityBadgesStrip />
      </section>
    </>
  );
}
