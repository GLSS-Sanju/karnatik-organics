import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { CheckCircle2, Printer, Truck } from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { OrderStatusBadge } from '../components/OrderStatusBadge';
import { SEOHead } from '../components/SEOHead';
import { useCustomerAuth } from '../context/AuthContext';
import type { OrderDetail } from '../types';

export function OrderConfirmationPage() {
  const { orderNumber } = useParams<{ orderNumber: string }>();
  const { customer, loading: authLoading } = useCustomerAuth();
  const navigate = useNavigate();

  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!authLoading && !customer) {
      navigate(`/login?next=/order-confirmation/${orderNumber}`);
      return;
    }
    if (!customer || !orderNumber) return;

    apiFetch<OrderDetail>(`/api/v1/orders/${encodeURIComponent(orderNumber)}`)
      .then(setOrder)
      .catch(() => setOrder(null))
      .finally(() => setLoading(false));
  }, [authLoading, customer, navigate, orderNumber]);

  if (loading) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12">
        <div className="card-surface h-72 animate-pulse bg-[var(--bg-subtle)]" />
      </div>
    );
  }

  if (!order) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-16 text-center">
        <h1 className="text-3xl font-bold">Order Not Found</h1>
        <p className="mt-2 text-sm text-[var(--text-muted)]">
          We could not find this order under your account.
        </p>
        <Link to="/account" className="btn-primary mt-6">
          Go to My Orders
        </Link>
      </div>
    );
  }

  const addr = order.shipping_address_snapshot;

  return (
    <>
      <SEOHead
        title={`Order ${order.order_number} Confirmed`}
        description="Order confirmation and printable receipt for your Karnatik Organics order."
        canonicalPath={`/order-confirmation/${order.order_number}`}
        noIndex
      />

      <div className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
        <div className="card-surface p-6 sm:p-8">
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[var(--border-subtle)] pb-6">
            <div className="flex items-start gap-3">
              <CheckCircle2 className="mt-1 h-7 w-7 text-[var(--status-success)]" />
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-[var(--accent-earth)]">
                  Order Confirmation
                </p>
                <h1 className="mt-0.5 text-2xl font-bold sm:text-3xl">
                  Thank you, {order.customer_name_snapshot}!
                </h1>
                <p className="mt-1 text-sm text-[var(--text-muted)]">
                  Order Number: <strong className="text-[var(--text-primary)]">{order.order_number}</strong> •{' '}
                  {new Date(order.created_at).toLocaleString('en-IN')}
                </p>
                {order.gst_enabled_snapshot && (
                  <p className="mt-0.5 text-xs text-[var(--text-muted)]">
                    Tax Invoice: <strong className="font-mono text-[var(--text-primary)]">{order.invoice_number || order.order_number}</strong>
                    {order.gstin_snapshot ? <> • GSTIN: <strong className="font-mono text-[var(--text-primary)]">{order.gstin_snapshot}</strong></> : null}
                    {order.gst_place_of_supply ? <> • Place of Supply: {order.gst_place_of_supply}</> : null}
                  </p>
                )}
              </div>
            </div>
            <div className="flex flex-col items-end gap-1.5">
              <OrderStatusBadge status={order.status} />
              <OrderStatusBadge status={order.payment_status} />
            </div>
          </div>

          <div className="mt-6 grid gap-6 sm:grid-cols-2">
            <div>
              <h2 className="font-sans text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">
                Customer &amp; Delivery Address
              </h2>
              <p className="mt-2 text-sm font-semibold">{addr.recipient_name}</p>
              <p className="text-sm text-[var(--text-muted)]">
                {addr.address_line1}
                {addr.address_line2 ? `, ${addr.address_line2}` : ''}
                {addr.landmark ? ` (${addr.landmark})` : ''}
              </p>
              <p className="text-sm text-[var(--text-muted)]">
                {addr.city}, {addr.state} — {addr.postal_code}
              </p>
              <p className="mt-1 text-sm text-[var(--text-muted)]">
                Mobile: {addr.mobile_number} • Email: {order.customer_email_snapshot}
              </p>
            </div>

            <div>
              <h2 className="font-sans text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">
                {order.gst_enabled_snapshot ? 'Tax Invoice Summary' : 'Payment Summary'}
              </h2>
              <p className="mt-2 text-sm">
                Method:{' '}
                <strong className="uppercase">
                  {order.payment_method === 'cod'
                    ? 'Cash on Delivery'
                    : order.payment_method === 'upi_manual'
                    ? 'Direct UPI'
                    : order.payment_method}
                </strong>
              </p>
              <p className="text-sm text-[var(--text-muted)]">
                Subtotal: {formatInr(order.subtotal_inr)}
              </p>
              {Number(order.discount_inr || 0) > 0 && (
                <p className="text-sm text-red-700 dark:text-red-300">
                  Discount: −{formatInr(order.discount_inr || '0.00')}
                </p>
              )}
              {order.gst_enabled_snapshot && (
                <div className="mt-1 space-y-0.5 border-y border-[var(--border-subtle)] py-1.5 text-xs text-[var(--text-muted)]">
                  <p>
                    Taxable Value: {formatInr(order.taxable_value_inr || '0.00')} ({order.gst_price_mode_snapshot || 'inclusive'})
                  </p>
                  {Number(order.igst_inr || 0) > 0 ? (
                    <p>IGST: {formatInr(order.igst_inr || '0.00')}</p>
                  ) : (
                    <>
                      <p>CGST: {formatInr(order.cgst_inr || '0.00')}</p>
                      <p>SGST: {formatInr(order.sgst_inr || '0.00')}</p>
                    </>
                  )}
                  <p className="font-semibold text-[var(--text-primary)]">
                    Total GST: {formatInr(order.total_gst_inr || '0.00')}
                  </p>
                </div>
              )}
              <p className="text-sm text-[var(--text-muted)]">
                Shipping: {formatInr(order.shipping_charge_inr)}
              </p>
              <p className="mt-1 text-base font-bold text-[var(--brand-primary)]">
                Grand Total: {formatInr(order.total_inr)}
              </p>
            </div>
          </div>

          <div className="mt-6 border-t border-[var(--border-subtle)] pt-6">
            <h2 className="font-sans text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">
              Purchased Items
            </h2>
            <div className="mt-3 divide-y divide-[var(--border-subtle)] text-sm">
              {order.items.map((item) => (
                <div key={item.id} className="flex items-center justify-between gap-4 py-2.5">
                  <div>
                    <p className="font-semibold">{item.product_name_snapshot}</p>
                    <p className="text-xs text-[var(--text-muted)]">
                      {item.weight_grams_snapshot}g × {item.quantity} ({formatInr(item.unit_price_inr)} each)
                      {item.hsn_code_snapshot ? ` • HSN: ${item.hsn_code_snapshot}` : ''}
                    </p>
                    {order.gst_enabled_snapshot && Number(item.gst_percent_snapshot || 0) > 0 && (
                      <p className="text-[11px] text-[var(--text-muted)]">
                        Taxable: {formatInr(item.taxable_value_inr || '0.00')} • GST {Number(item.gst_percent_snapshot).toFixed(0)}%: {formatInr(item.gst_amount_inr || '0.00')}
                        {Number(item.igst_inr || 0) > 0
                          ? ` (IGST ${formatInr(item.igst_inr || '0.00')})`
                          : ` (CGST ${formatInr(item.cgst_inr || '0.00')} + SGST ${formatInr(item.sgst_inr || '0.00')})`}
                      </p>
                    )}
                  </div>
                  <span className="font-semibold">{formatInr(item.line_total_inr)}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="no-print mt-8 flex flex-wrap gap-3">
            <Link to={`/orders/${order.order_number}/track`} className="btn-primary">
              <Truck className="h-4 w-4" />
              Track Delivery
            </Link>
            <button type="button" onClick={() => window.print()} className="btn-secondary">
              <Printer className="h-4 w-4" />
              Print Receipt
            </button>
            <Link to="/shop" className="btn-secondary">
              Continue Shopping
            </Link>
          </div>
        </div>
      </div>
    </>
  );
}
