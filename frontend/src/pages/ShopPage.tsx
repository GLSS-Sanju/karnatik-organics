import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Leaf,
  RefreshCw,
  Search,
  SlidersHorizontal,
} from 'lucide-react';
import { apiFetch, apiFetchWithHeaders } from '../api/client';
import { ProductCard } from '../components/ProductCard';
import { SEOHead } from '../components/SEOHead';
import type { Category, ProductSummary } from '../types';

const PAGE_SIZE = 10;

export function ShopPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [products, setProducts] = useState<ProductSummary[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [totalCount, setTotalCount] = useState(0);
  const [totalPages, setTotalPages] = useState(1);

  const search = searchParams.get('search') || '';
  const category = searchParams.get('category') || '';
  const sort = searchParams.get('sort') || 'featured';
  const minPrice = searchParams.get('min_price') || '';
  const maxPrice = searchParams.get('max_price') || '';
  const inStockOnly = searchParams.get('in_stock') === 'true';
  const page = Math.max(1, Number.parseInt(searchParams.get('page') || '1', 10) || 1);

  const [searchInput, setSearchInput] = useState(search);
  const [minPriceInput, setMinPriceInput] = useState(minPrice);
  const [maxPriceInput, setMaxPriceInput] = useState(maxPrice);

  useEffect(() => {
    setSearchInput(search);
    setMinPriceInput(minPrice);
    setMaxPriceInput(maxPrice);
  }, [search, minPrice, maxPrice]);

  useEffect(() => {
    apiFetch<Category[]>('/api/v1/categories')
      .then(setCategories)
      .catch(() => setCategories([]));
  }, []);

  const fetchProducts = useCallback(() => {
    let active = true;
    setLoading(true);
    setLoadError(null);
    const qs = new URLSearchParams();
    if (search) qs.set('search', search);
    if (category) qs.set('category', category);
    if (sort) qs.set('sort', sort);
    if (minPrice) qs.set('min_price', minPrice);
    if (maxPrice) qs.set('max_price', maxPrice);
    if (inStockOnly) qs.set('in_stock', 'true');
    qs.set('page', String(page));
    qs.set('page_size', String(PAGE_SIZE));

    apiFetchWithHeaders<ProductSummary[]>(`/api/v1/products?${qs.toString()}`)
      .then(({ data, headers }) => {
        if (!active) return;
        setProducts(data);
        const headerCount = Number.parseInt(headers.get('X-Total-Count') || '', 10);
        const headerPages = Number.parseInt(headers.get('X-Total-Pages') || '', 10);
        setTotalCount(Number.isFinite(headerCount) ? headerCount : data.length);
        setTotalPages(Number.isFinite(headerPages) && headerPages >= 1 ? headerPages : 1);
      })
      .catch((err) => {
        if (active) {
          setProducts([]);
          setTotalCount(0);
          setTotalPages(1);
          setLoadError(
            err instanceof Error
              ? err.message
              : 'Unable to load products right now. Please try again.',
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [category, inStockOnly, maxPrice, minPrice, page, search, sort]);

  useEffect(() => {
    return fetchProducts();
  }, [fetchProducts]);

  const updateParam = (key: string, value: string, resetPage = true) => {
    const next = new URLSearchParams(searchParams);
    if (value) next.set(key, value);
    else next.delete(key);
    if (resetPage && key !== 'page') next.delete('page');
    setSearchParams(next);
  };

  const applyPriceRange = (e: React.FormEvent) => {
    e.preventDefault();
    const next = new URLSearchParams(searchParams);
    if (minPriceInput.trim()) next.set('min_price', minPriceInput.trim());
    else next.delete('min_price');
    if (maxPriceInput.trim()) next.set('max_price', maxPriceInput.trim());
    else next.delete('max_price');
    next.delete('page');
    setSearchParams(next);
  };

  const resetAllFilters = () => {
    setSearchInput('');
    setMinPriceInput('');
    setMaxPriceInput('');
    setSearchParams(new URLSearchParams());
  };

  const siteOrigin =
    typeof window !== 'undefined' && window.location?.origin
      ? window.location.origin
      : 'https://karnatik-organics-s1ql.vercel.app';

  return (
    <>
      <SEOHead
        title="Shop Handmade Soaps"
        description="Browse all handmade soap bars by Karnatik Organics with INR pricing, weights, live stock availability, category filtering, and sorting."
        canonicalPath="/shop"
        ogImage="/images/brand/og-preview.jpg"
        ogImageAlt="Shop Karnatik Organics small-batch handmade soaps"
        structuredData={{
          '@context': 'https://schema.org',
          '@type': 'CollectionPage',
          name: 'Shop Handmade Soaps | Karnatik Organics',
          url: `${siteOrigin}/shop`,
          description:
            'Browse small-batch handmade soaps crafted in Karnataka with transparent pricing and verified ingredients.',
        }}
      />

      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="border-b border-[var(--border-subtle)] pb-6">
          <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-widest text-[var(--accent-earth)]">
            <Leaf className="h-3.5 w-3.5 text-[#C6A65B]" aria-hidden="true" />
            <span>Handmade Bathing Bars</span>
          </div>
          <div className="mt-1 flex flex-wrap items-end justify-between gap-3">
            <div>
              <h1 className="text-3xl font-bold text-[#183D27] dark:text-[var(--text-primary)] sm:text-4xl">
                Shop Karnatik Organics
              </h1>
              <p className="mt-2 text-sm text-[var(--text-muted)]">
                Explore our small-batch soap collection with verified pricing and live inventory
                status.
              </p>
            </div>
            {!loading && !loadError && (
              <p className="text-xs font-medium text-[var(--text-muted)]">
                Showing {products.length} of {totalCount} soap(s)
              </p>
            )}
          </div>
        </div>

        {/* Filter & Search Bar */}
        <div className="mt-6 space-y-3 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 shadow-sm">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                updateParam('search', searchInput.trim());
              }}
              className="relative flex flex-1 gap-2"
            >
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[var(--text-muted)]" />
                <input
                  type="search"
                  aria-label="Search products"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Search soaps or ingredients..."
                  className="input-field pl-9"
                />
              </div>
              <button type="submit" className="btn-primary px-5">
                Search
              </button>
            </form>

            <div className="flex flex-wrap items-center gap-2.5">
              <div className="flex items-center gap-2">
                <SlidersHorizontal className="h-4 w-4 text-[var(--text-muted)]" />
                <label htmlFor="category-filter" className="sr-only">
                  Filter by category
                </label>
                <select
                  id="category-filter"
                  value={category}
                  onChange={(e) => updateParam('category', e.target.value)}
                  className="input-field w-auto py-2 text-sm"
                >
                  <option value="">All Categories</option>
                  {categories.map((cat) => (
                    <option key={cat.id} value={cat.slug}>
                      {cat.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="sort-order" className="sr-only">
                  Sort products
                </label>
                <select
                  id="sort-order"
                  value={sort}
                  onChange={(e) => updateParam('sort', e.target.value)}
                  className="input-field w-auto py-2 text-sm"
                >
                  <option value="featured">Featured First</option>
                  <option value="price_asc">Price: Low to High</option>
                  <option value="price_desc">Price: High to Low</option>
                  <option value="newest">Newest First</option>
                </select>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-subtle)]/70 pt-3 text-xs">
            <form onSubmit={applyPriceRange} className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-[var(--text-muted)]">Price (₹):</span>
              <input
                type="number"
                min={0}
                step="1"
                aria-label="Minimum price INR"
                value={minPriceInput}
                onChange={(e) => setMinPriceInput(e.target.value)}
                placeholder="Min"
                className="input-field w-24 py-1.5 text-xs"
              />
              <span className="text-[var(--text-muted)]">to</span>
              <input
                type="number"
                min={0}
                step="1"
                aria-label="Maximum price INR"
                value={maxPriceInput}
                onChange={(e) => setMaxPriceInput(e.target.value)}
                placeholder="Max"
                className="input-field w-24 py-1.5 text-xs"
              />
              <button type="submit" className="btn-secondary px-3 py-1.5 text-xs">
                Apply
              </button>
            </form>

            <div className="flex flex-wrap items-center gap-4">
              <label className="flex cursor-pointer items-center gap-2 font-medium text-[var(--text-primary)]">
                <input
                  type="checkbox"
                  checked={inStockOnly}
                  onChange={(e) => updateParam('in_stock', e.target.checked ? 'true' : '')}
                  className="h-4 w-4 rounded border-[var(--border-subtle)] text-[var(--brand-primary)]"
                />
                <span>In stock only</span>
              </label>

              {(search || category || minPrice || maxPrice || inStockOnly || sort !== 'featured') && (
                <button
                  type="button"
                  onClick={resetAllFilters}
                  className="font-semibold text-[var(--brand-primary)] underline hover:opacity-80"
                >
                  Clear All
                </button>
              )}
            </div>
          </div>
        </div>

        {/* Grid */}
        {loading ? (
          <div className="mt-8 grid grid-cols-2 gap-3 sm:gap-5 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
            {[1, 2, 3, 4, 5].map((n) => (
              <div key={n} className="card-surface h-80 animate-pulse bg-[var(--bg-subtle)]" />
            ))}
          </div>
        ) : loadError ? (
          <div
            role="alert"
            className="card-surface mt-10 flex flex-col items-center justify-between gap-4 border-red-200 bg-red-50/70 p-8 text-center dark:border-red-900/50 dark:bg-red-950/30 sm:flex-row sm:text-left"
          >
            <div className="flex items-start gap-3">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-[var(--status-danger)]" />
              <div>
                <h2 className="text-lg font-bold text-[var(--text-primary)]">
                  Unable to load soap catalogue
                </h2>
                <p className="mt-1 text-sm text-[var(--text-muted)]">{loadError}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => fetchProducts()}
              className="btn-secondary shrink-0 px-5 py-2 text-sm"
            >
              <RefreshCw className="h-4 w-4" aria-hidden="true" />
              Retry
            </button>
          </div>
        ) : products.length === 0 ? (
          <div className="card-surface mt-10 p-10 text-center">
            <h2 className="text-xl font-bold">No matching soaps found</h2>
            <p className="mt-2 text-sm text-[var(--text-muted)]">
              Try clearing your search keyword or category filter.
            </p>
            <button
              type="button"
              onClick={resetAllFilters}
              className="btn-secondary mt-5"
            >
              Reset Filters
            </button>
          </div>
        ) : (
          <>
            <div className="mt-8 grid grid-cols-2 gap-3 sm:gap-5 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
              {products.map((prod) => (
                <ProductCard key={prod.id} product={prod} />
              ))}
            </div>

            {totalPages > 1 && (
              <nav
                aria-label="Shop pagination"
                className="mt-10 flex items-center justify-center gap-3"
              >
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => updateParam('page', String(page - 1), false)}
                  className="btn-secondary px-4 py-2 text-xs"
                >
                  <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                  Previous
                </button>
                <span className="text-xs font-semibold text-[var(--text-muted)]">
                  Page {page} of {totalPages}
                </span>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => updateParam('page', String(page + 1), false)}
                  className="btn-secondary px-4 py-2 text-xs"
                >
                  Next
                  <ChevronRight className="h-4 w-4" aria-hidden="true" />
                </button>
              </nav>
            )}
          </>
        )}
      </div>
    </>
  );
}
