import { Link, useNavigate } from 'react-router-dom';
import { Minus, Plus, ShoppingBag, Trash2 } from 'lucide-react';
import { formatInr } from '../api/client';
import { SEOHead } from '../components/SEOHead';
import { useCustomerAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { useToast } from '../context/ToastContext';

export function CartPage() {
  const { cart, updateQuantity, removeItem } = useCart();
  const { customer } = useCustomerAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const handleQty = async (productId: string, nextQty: number) => {
    try {
      await updateQuantity(productId, nextQty);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update quantity.', 'error');
    }
  };

  const handleCheckout = () => {
    if (!customer) {
      navigate('/login?next=/checkout');
      return;
    }
    navigate('/checkout');
  };

  return (
    <>
      <SEOHead
        title="Shopping Cart"
        description="Review your selected handmade soaps, adjust quantities, and proceed to checkout."
        canonicalPath="/cart"
        noIndex
      />

      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold">Shopping Cart</h1>

        {cart.items.length === 0 ? (
          <div className="card-surface mt-8 p-12 text-center">
            <ShoppingBag className="mx-auto h-10 w-10 text-[var(--text-muted)]" />
            <h2 className="mt-4 text-xl font-bold">Your cart is empty</h2>
            <p className="mt-2 text-sm text-[var(--text-muted)]">
              Explore our handmade soaps crafted in Karnataka.
            </p>
            <Link to="/shop" className="btn-primary mt-6">
              Browse Soaps
            </Link>
          </div>
        ) : (
          <div className="mt-8 grid gap-8 lg:grid-cols-3">
            <div className="space-y-4 lg:col-span-2">
              {cart.items.map((item) => (
                <div
                  key={item.product_id}
                  className="card-surface flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="flex items-center gap-4">
                    <img
                      src={item.primary_image || '/images/products/coconut-radiance.jpg'}
                      alt={item.name}
                      width={96}
                      height={80}
                      className="h-20 w-24 rounded-xl bg-[var(--bg-subtle)] object-contain p-1"
                    />
                    <div>
                      <Link
                        to={`/products/${item.slug}`}
                        className="font-serif text-lg font-bold hover:text-[var(--brand-primary)]"
                      >
                        {item.name}
                      </Link>
                      <p className="text-xs text-[var(--text-muted)]">
                        {item.weight_grams}g • {formatInr(item.unit_price_inr)} each
                      </p>
                      <p className="mt-1 text-xs font-medium text-[var(--brand-primary)]">
                        {item.available_quantity > 0
                          ? `${item.available_quantity} available in stock`
                          : 'Out of stock'}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center justify-between gap-4 sm:justify-end">
                    <div className="inline-flex items-center rounded-lg border border-[var(--border-subtle)]">
                      <button
                        type="button"
                        aria-label={`Decrease quantity of ${item.name}`}
                        onClick={() => void handleQty(item.product_id, item.quantity - 1)}
                        className="p-2"
                      >
                        <Minus className="h-3.5 w-3.5" />
                      </button>
                      <span className="min-w-[2rem] text-center text-sm font-semibold">
                        {item.quantity}
                      </span>
                      <button
                        type="button"
                        aria-label={`Increase quantity of ${item.name}`}
                        disabled={item.quantity >= item.available_quantity}
                        onClick={() => void handleQty(item.product_id, item.quantity + 1)}
                        className="p-2 disabled:opacity-40"
                      >
                        <Plus className="h-3.5 w-3.5" />
                      </button>
                    </div>

                    <span className="min-w-[5.5rem] text-right font-bold">
                      {formatInr(item.line_total_inr)}
                    </span>

                    <button
                      type="button"
                      aria-label={`Remove ${item.name}`}
                      onClick={() => void removeItem(item.product_id)}
                      className="rounded-lg p-2 text-[var(--status-danger)] hover:bg-red-50 dark:hover:bg-red-950/40"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <div className="card-surface h-fit p-6">
              <h2 className="text-xl font-bold">Order Summary</h2>
              <dl className="mt-4 space-y-2.5 text-sm">
                <div className="flex justify-between">
                  <dt className="text-[var(--text-muted)]">Subtotal ({cart.item_count} items)</dt>
                  <dd className="font-semibold">{formatInr(cart.subtotal_inr)}</dd>
                </div>
                {cart.gst_enabled && Number.parseFloat(cart.total_gst_inr || '0') > 0 && (
                  <div className="space-y-1 rounded-lg bg-[var(--bg-subtle)] p-2.5 text-xs">
                    <div className="flex justify-between">
                      <dt className="text-[var(--text-muted)]">
                        Taxable Value ({cart.gst_price_mode === 'exclusive' ? 'GST Extra' : 'Incl. GST'})
                      </dt>
                      <dd>{formatInr(cart.taxable_value_inr || '0.00')}</dd>
                    </div>
                    {Number.parseFloat(cart.igst_inr || '0') > 0 ? (
                      <div className="flex justify-between">
                        <dt className="text-[var(--text-muted)]">Est. IGST</dt>
                        <dd>{formatInr(cart.igst_inr || '0.00')}</dd>
                      </div>
                    ) : (
                      <>
                        <div className="flex justify-between">
                          <dt className="text-[var(--text-muted)]">Est. CGST</dt>
                          <dd>{formatInr(cart.cgst_inr || '0.00')}</dd>
                        </div>
                        <div className="flex justify-between">
                          <dt className="text-[var(--text-muted)]">Est. SGST</dt>
                          <dd>{formatInr(cart.sgst_inr || '0.00')}</dd>
                        </div>
                      </>
                    )}
                    <div className="flex justify-between font-semibold">
                      <dt>Total GST</dt>
                      <dd>{formatInr(cart.total_gst_inr || '0.00')}</dd>
                    </div>
                  </div>
                )}
                <div className="flex justify-between">
                  <dt className="text-[var(--text-muted)]">Shipping Charges</dt>
                  <dd className="font-semibold">
                    {Number.parseFloat(cart.shipping_charge_inr) === 0
                      ? 'Free'
                      : formatInr(cart.shipping_charge_inr)}
                  </dd>
                </div>
                {Number.parseFloat(cart.free_shipping_threshold_inr) > 0 && (
                  <p className="text-xs text-[var(--text-muted)]">
                    Free shipping on orders above {formatInr(cart.free_shipping_threshold_inr)}.
                  </p>
                )}
                <hr className="border-[var(--border-subtle)]" />
                <div className="flex justify-between text-base font-bold">
                  <dt>Total</dt>
                  <dd className="text-[var(--brand-primary)]">{formatInr(cart.total_inr)}</dd>
                </div>
              </dl>

              <button type="button" onClick={handleCheckout} className="btn-primary mt-6 w-full py-3">
                {customer ? 'Proceed to Checkout' : 'Sign In & Checkout'}
              </button>
              <Link to="/shop" className="btn-secondary mt-3 w-full">
                Continue Shopping
              </Link>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
