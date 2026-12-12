import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ShoppingBag, Zap } from 'lucide-react';
import { formatInr } from '../api/client';
import { useCart } from '../context/CartContext';
import { useToast } from '../context/ToastContext';
import type { ProductSummary } from '../types';
import { getProductPastelTheme, toWebpUrl } from '../utils/productTheme';
import { ProductBotanicalAccent } from './BotanicalOrnaments';

export function ProductCard({ product }: { product: ProductSummary }) {
  const { addToCart } = useCart();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);

  const outOfStock = product.available_quantity <= 0 || product.stock_status === 'out_of_stock';
  const lowStock = !outOfStock && product.stock_status === 'low_stock';
  const imageSrc = product.primary_image || '/images/products/coconut-radiance.jpg';
  const webpSrc = toWebpUrl(imageSrc);
  const pastel = getProductPastelTheme(`${product.slug} ${product.name}`);

  const handleAdd = async () => {
    setBusy(true);
    try {
      await addToCart(product, 1);
      showToast(`${product.name} added to cart.`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to add item.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleBuyNow = async () => {
    setBusy(true);
    try {
      await addToCart(product, 1);
      navigate('/checkout');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to proceed.', 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <article
      className={`group flex flex-col overflow-hidden rounded-2xl border bg-[#FFFDF6] shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-lg dark:bg-[var(--bg-surface)] ${pastel.cardBorder}`}
    >
      <Link
        to={`/products/${product.slug}`}
        className={`relative block aspect-[4/3] overflow-hidden p-3 sm:aspect-square sm:p-4 ${pastel.stageBg}`}
      >
        <picture>
          {webpSrc && <source srcSet={webpSrc} type="image/webp" />}
          <img
            src={imageSrc}
            alt={product.name}
            width={768}
            height={768}
            loading="lazy"
            decoding="async"
            className="relative z-10 h-full w-full object-contain drop-shadow-sm transition-transform duration-500 ease-out group-hover:scale-105"
          />
        </picture>
        <ProductBotanicalAccent variant={pastel.variant} />
        {(outOfStock || lowStock) && (
          <div className="absolute left-2.5 top-2.5 z-30">
            {outOfStock ? (
              <span className="rounded-full bg-red-600 px-2.5 py-0.5 text-[10px] font-semibold text-white">
                Out of Stock
              </span>
            ) : (
              <span className="rounded-full bg-amber-600 px-2.5 py-0.5 text-[10px] font-semibold text-white">
                Low Stock ({product.available_quantity})
              </span>
            )}
          </div>
        )}
      </Link>

      <div className="flex flex-1 flex-col p-3 text-center sm:p-4">
        <div className="flex flex-wrap items-center justify-center gap-1.5">
          <span
            className={`inline-block rounded-full px-2 py-0.5 text-[10px] font-semibold ${pastel.pillBg} ${pastel.pillText}`}
          >
            {pastel.skinFocus || product.category_name}
          </span>
          {product.is_placeholder_data && (
            <span
              title="Initial sample placeholder price or copy pending confirmation"
              className="rounded-full bg-[var(--bg-subtle)] px-2 py-0.5 text-[10px] font-medium text-[var(--text-muted)]"
            >
              Sample Price
            </span>
          )}
        </div>

        <h3 className="mt-2 font-serif text-base font-bold leading-snug text-[#183D27] dark:text-[var(--text-primary)]">
          <Link
            to={`/products/${product.slug}`}
            className="transition-colors hover:text-[#214B32] dark:hover:text-[var(--brand-primary)]"
          >
            {product.name}
          </Link>
        </h3>

        <p className="mt-1 line-clamp-2 flex-1 text-xs leading-relaxed text-[var(--text-muted)]">
          {product.short_description}
        </p>

        <div className="mt-2.5 flex items-baseline justify-center gap-1.5">
          <span className="text-sm font-bold text-[#183D27] dark:text-[var(--brand-primary)]">
            {formatInr(product.price_inr)}
          </span>
          <span className="text-[11px] text-[var(--text-muted)]">• {product.weight_grams}g</span>
        </div>

        <div className="mt-3 flex flex-col gap-1.5 sm:grid sm:grid-cols-2 sm:gap-2">
          <button
            type="button"
            disabled={outOfStock || busy}
            onClick={handleAdd}
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-[#183D27] px-2.5 py-2 text-xs font-semibold text-[#FFFDF6] transition-colors hover:bg-[#214B32] disabled:cursor-not-allowed disabled:opacity-50 dark:bg-[var(--brand-primary)] dark:text-slate-950"
          >
            <ShoppingBag className="h-3.5 w-3.5 shrink-0" />
            <span>Add to Cart</span>
          </button>
          <button
            type="button"
            disabled={outOfStock || busy}
            onClick={handleBuyNow}
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-2 text-xs font-semibold text-[#183D27] transition-colors hover:border-[#183D27]/40 hover:bg-[var(--bg-subtle)] disabled:cursor-not-allowed disabled:opacity-50 dark:text-[var(--text-primary)]"
          >
            <Zap className="h-3.5 w-3.5 shrink-0 text-[#C6A65B]" />
            <span>Buy Now</span>
          </button>
        </div>
      </div>
    </article>
  );
}
