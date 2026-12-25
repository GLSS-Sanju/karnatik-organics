import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronRight,
  Minus,
  Plus,
  ShoppingBag,
  Star,
  Zap,
} from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { ProductMediaGallery } from '../components/ProductMediaGallery';
import { SEOHead } from '../components/SEOHead';
import { useCustomerAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { useToast } from '../context/ToastContext';
import type { ProductDetail } from '../types';
import { getProductPastelTheme } from '../utils/productTheme';

export function ProductDetailPage() {
  const { slug } = useParams<{ slug: string }>();
  const navigate = useNavigate();
  const { addToCart } = useCart();
  const { customer } = useCustomerAuth();
  const { showToast } = useToast();

  const [product, setProduct] = useState<ProductDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeImage, setActiveImage] = useState<string>('');
  const [quantity, setQuantity] = useState(1);
  const [busy, setBusy] = useState(false);

  // Review state
  const [rating, setRating] = useState(5);
  const [reviewTitle, setReviewTitle] = useState('');
  const [reviewComment, setReviewComment] = useState('');
  const [reviewSubmitting, setReviewSubmitting] = useState(false);

  const loadProduct = async () => {
    if (!slug) return;
    setLoading(true);
    try {
      const data = await apiFetch<ProductDetail>(`/api/v1/products/${encodeURIComponent(slug)}`);
      setProduct(data);
      const firstImg =
        data.images.find((i) => i.is_primary)?.file_path ||
        data.images[0]?.file_path ||
        '/images/products/coconut-radiance.jpg';
      setActiveImage(firstImg);
    } catch {
      setProduct(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadProduct();
  }, [slug]);

  if (loading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-12">
        <div className="card-surface h-96 animate-pulse bg-[var(--bg-subtle)]" />
      </div>
    );
  }

  if (!product) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16 text-center">
        <h1 className="text-3xl font-bold">Product Not Found</h1>
        <p className="mt-2 text-sm text-[var(--text-muted)]">
          This soap listing may have been deactivated or moved.
        </p>
        <Link to="/shop" className="btn-primary mt-6">
          Return to Shop
        </Link>
      </div>
    );
  }

  const outOfStock = product.available_quantity <= 0;
  const pastel = getProductPastelTheme(`${product.slug} ${product.name}`);

  const handleAddToCart = async () => {
    setBusy(true);
    try {
      await addToCart(product, quantity);
      showToast(`Added ${quantity} × ${product.name} to cart.`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Could not add to cart.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleBuyNow = async () => {
    setBusy(true);
    try {
      await addToCart(product, quantity);
      navigate('/checkout');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to proceed.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    setReviewSubmitting(true);
    try {
      await apiFetch(`/api/v1/products/${encodeURIComponent(product.slug)}/reviews`, {
        method: 'POST',
        body: JSON.stringify({
          rating,
          title: reviewTitle.trim() || null,
          comment: reviewComment.trim(),
        }),
      });
      setReviewTitle('');
      setReviewComment('');
      showToast('Review saved successfully.', 'success');
      await loadProduct();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to save review.', 'error');
    } finally {
      setReviewSubmitting(false);
    }
  };

  const siteOrigin =
    typeof window !== 'undefined' && window.location?.origin
      ? window.location.origin
      : 'https://karnatik-organics-s1ql.vercel.app';
  const productImageUrl = activeImage
    ? activeImage.startsWith('http')
      ? activeImage
      : `${siteOrigin}${activeImage}`
    : `${siteOrigin}/images/brand/og-preview.jpg`;

  const structuredSchemas: Array<Record<string, unknown>> = [
    {
      '@context': 'https://schema.org',
      '@type': 'Product',
      name: product.name,
      sku: product.sku,
      image: [productImageUrl],
      description: product.short_description,
      brand: { '@type': 'Brand', name: 'Karnatik Organics' },
      offers: {
        '@type': 'Offer',
        url: `${siteOrigin}/products/${product.slug}`,
        priceCurrency: 'INR',
        price: product.price_inr,
        availability: outOfStock
          ? 'https://schema.org/OutOfStock'
          : 'https://schema.org/InStock',
      },
      ...(product.average_rating !== null && product.review_count > 0
        ? {
            aggregateRating: {
              '@type': 'AggregateRating',
              ratingValue: product.average_rating,
              reviewCount: product.review_count,
            },
          }
        : {}),
    },
    {
      '@context': 'https://schema.org',
      '@type': 'BreadcrumbList',
      itemListElement: [
        { '@type': 'ListItem', position: 1, name: 'Home', item: `${siteOrigin}/` },
        { '@type': 'ListItem', position: 2, name: 'Shop', item: `${siteOrigin}/shop` },
        {
          '@type': 'ListItem',
          position: 3,
          name: product.name,
          item: `${siteOrigin}/products/${product.slug}`,
        },
      ],
    },
  ];

  return (
    <>
      <SEOHead
        title={product.name}
        description={product.short_description}
        canonicalPath={`/products/${product.slug}`}
        ogType="product"
        ogImage={activeImage || '/images/brand/og-preview.jpg'}
        ogImageAlt={`${product.name} (${product.weight_grams}g) — Karnatik Organics handmade soap`}
        structuredData={structuredSchemas}
      />

      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        {/* Breadcrumb */}
        <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
          <Link to="/" className="hover:text-[var(--text-primary)]">
            Home
          </Link>
          <ChevronRight className="h-3.5 w-3.5" />
          <Link to="/shop" className="hover:text-[var(--text-primary)]">
            Shop
          </Link>
          <ChevronRight className="h-3.5 w-3.5" />
          <span className="font-semibold text-[var(--text-primary)]">{product.name}</span>
        </nav>

        <div className="mt-6 grid gap-10 lg:grid-cols-2">
          {/* Amazon/Flipkart-style Photo & Video Gallery */}
          <ProductMediaGallery
            productName={product.name}
            images={
              product.images.length > 0
                ? product.images
                : activeImage
                  ? [
                      {
                        id: 'fallback',
                        file_path: activeImage,
                        alt_text: product.name,
                        display_order: 0,
                        is_primary: true,
                      },
                    ]
                  : []
            }
            videos={product.videos || []}
            stageBgClass={pastel.stageBg}
            cardBorderClass={pastel.cardBorder}
            onActiveImageChange={setActiveImage}
          />

          {/* Info & Buy */}
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-[var(--accent-pastel)] px-3 py-0.5 text-xs font-semibold text-[var(--brand-primary)]">
                {product.category_name}
              </span>
              <span className="text-xs font-medium text-[var(--text-muted)]">
                Net Weight: {product.weight_grams}g • SKU: {product.sku}
              </span>
            </div>

            <h1 className="mt-3 text-3xl font-bold sm:text-4xl">{product.name}</h1>

            <div className="mt-3 flex items-center gap-4">
              <span className="text-2xl font-bold text-[var(--brand-primary)]">
                {formatInr(product.price_inr)}
              </span>
              {outOfStock ? (
                <span className="rounded-full bg-red-100 px-3 py-0.5 text-xs font-semibold text-red-800 dark:bg-red-950 dark:text-red-200">
                  Out of Stock
                </span>
              ) : product.available_quantity <= 5 ? (
                <span className="rounded-full bg-amber-100 px-3 py-0.5 text-xs font-semibold text-amber-900 dark:bg-amber-950 dark:text-amber-200">
                  Only {product.available_quantity} left — order soon!
                </span>
              ) : (
                <span className="rounded-full bg-emerald-100 px-3 py-0.5 text-xs font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                  {product.available_quantity} in stock
                </span>
              )}
            </div>

            {product.is_placeholder_data && (
              <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200">
                <AlertTriangle className="h-4 w-4 shrink-0" />
                <span>
                  Sample Placeholder Notice: Product copy, pricing, and ingredients on this initial
                  item should be reviewed and replaced with verified business details in Admin
                  Console.
                </span>
              </div>
            )}

            <p className="mt-5 text-sm leading-relaxed text-[var(--text-muted)] sm:text-base">
              {product.description}
            </p>

            {/* Quantity & Actions */}
            <div className="mt-6 flex flex-wrap items-center gap-4">
              <div className="inline-flex items-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)]">
                <button
                  type="button"
                  aria-label="Decrease quantity"
                  disabled={outOfStock || quantity <= 1}
                  onClick={() => setQuantity((q) => Math.max(1, q - 1))}
                  className="p-2.5 disabled:opacity-40"
                >
                  <Minus className="h-4 w-4" />
                </button>
                <span className="min-w-[2.5rem] text-center text-sm font-semibold">{quantity}</span>
                <button
                  type="button"
                  aria-label="Increase quantity"
                  disabled={outOfStock || quantity >= product.available_quantity}
                  onClick={() =>
                    setQuantity((q) => Math.min(product.available_quantity, q + 1))
                  }
                  className="p-2.5 disabled:opacity-40"
                >
                  <Plus className="h-4 w-4" />
                </button>
              </div>

              <button
                type="button"
                disabled={outOfStock || busy}
                onClick={handleAddToCart}
                className="btn-secondary flex-1 sm:flex-none"
              >
                <ShoppingBag className="h-4 w-4" />
                Add to Cart
              </button>

              <button
                type="button"
                disabled={outOfStock || busy}
                onClick={handleBuyNow}
                className="btn-primary flex-1 sm:flex-none"
              >
                <Zap className="h-4 w-4" />
                Buy Now
              </button>
            </div>

            {/* Verified Details Grid */}
            <div className="mt-8 space-y-4">
              {[
                { label: 'Ingredients', value: product.ingredients },
                { label: 'Benefits', value: product.benefits },
                { label: 'Usage Instructions', value: product.usage_instructions },
                { label: 'Storage Instructions', value: product.storage_instructions },
              ].map((block) => (
                <div
                  key={block.label}
                  className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4"
                >
                  <h2 className="font-sans text-xs font-bold uppercase tracking-wider text-[var(--accent-earth)]">
                    {block.label}
                  </h2>
                  <p className="mt-1.5 text-sm leading-relaxed text-[var(--text-primary)]">
                    {block.value}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Customer Reviews */}
        <section className="mt-14 border-t border-[var(--border-subtle)] pt-10">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-2xl font-bold">Customer Reviews</h2>
              <p className="mt-1 text-sm text-[var(--text-muted)]">
                {product.review_count > 0
                  ? `${product.average_rating} / 5 average across ${product.review_count} review(s)`
                  : 'No reviews submitted yet for this soap.'}
              </p>
            </div>
          </div>

          <div className="mt-6 grid gap-8 lg:grid-cols-3">
            <div className="space-y-4 lg:col-span-2">
              {product.reviews.length === 0 ? (
                <div className="card-surface p-6 text-sm text-[var(--text-muted)]">
                  Be the first verified customer to share your experience with {product.name}.
                </div>
              ) : (
                product.reviews.map((rev) => (
                  <div key={rev.id} className="card-surface p-5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold">{rev.reviewer_name}</span>
                        {rev.verified_purchase && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200">
                            <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                            Verified Purchase
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-0.5 text-amber-500">
                        {Array.from({ length: rev.rating }).map((_, idx) => (
                          <Star key={idx} className="h-4 w-4 fill-current" />
                        ))}
                      </div>
                    </div>
                    {rev.title && <p className="mt-1.5 text-sm font-semibold">{rev.title}</p>}
                    <p className="mt-1 text-sm text-[var(--text-muted)]">{rev.comment}</p>
                    <p className="mt-2 text-xs text-[var(--text-muted)]">
                      {new Date(rev.created_at).toLocaleDateString('en-IN')}
                    </p>
                  </div>
                ))
              )}
            </div>

            <div className="card-surface p-6">
              <h3 className="text-lg font-bold">Write a Review</h3>
              {customer ? (
                <form onSubmit={handleSubmitReview} className="mt-4 space-y-3">
                  <div>
                    <label htmlFor="review-rating" className="block text-xs font-semibold">
                      Rating
                    </label>
                    <select
                      id="review-rating"
                      value={rating}
                      onChange={(e) => setRating(Number(e.target.value))}
                      className="input-field mt-1"
                    >
                      {[5, 4, 3, 2, 1].map((r) => (
                        <option key={r} value={r}>
                          {r} Star{r > 1 ? 's' : ''}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="review-title" className="block text-xs font-semibold">
                      Headline (Optional)
                    </label>
                    <input
                      id="review-title"
                      type="text"
                      maxLength={120}
                      value={reviewTitle}
                      onChange={(e) => setReviewTitle(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <div>
                    <label htmlFor="review-comment" className="block text-xs font-semibold">
                      Your Review
                    </label>
                    <textarea
                      id="review-comment"
                      required
                      minLength={5}
                      rows={4}
                      value={reviewComment}
                      onChange={(e) => setReviewComment(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={reviewSubmitting}
                    className="btn-primary w-full"
                  >
                    {reviewSubmitting ? 'Submitting...' : 'Submit Review'}
                  </button>
                </form>
              ) : (
                <div className="mt-3 text-sm text-[var(--text-muted)]">
                  <p>Sign in to your customer account to leave a review.</p>
                  <Link to="/login" className="btn-secondary mt-4 w-full">
                    Sign In
                  </Link>
                </div>
              )}
            </div>
          </div>
        </section>
      </div>
    </>
  );
}
