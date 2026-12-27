import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Calendar,
  CheckCircle2,
  KeyRound,
  Lock,
  MapPin,
  Printer,
  ShieldCheck,
  Tag,
  Truck,
  XCircle,
} from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { ConfirmModal } from '../components/ConfirmModal';
import {
  OrderProgressTracker,
  OrderStatusBadge,
  formatOrderStatus,
} from '../components/OrderStatusBadge';
import { SEOHead } from '../components/SEOHead';
import { useCustomerAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import type { OrderDetail } from '../types';

export function OrderTrackingPage() {
  const { orderNumber } = useParams<{ orderNumber: string }>();
  const { customer, loading: authLoading } = useCustomerAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelBusy, setCancelBusy] = useState(false);

  const loadOrder = async () => {
    if (!orderNumber) return;
    try {
      const data = await apiFetch<OrderDetail>(
        `/api/v1/orders/${encodeURIComponent(orderNumber)}`
      );
      setOrder(data);
    } catch {
      setOrder(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!authLoading && !customer) {
      navigate(`/login?next=/orders/${orderNumber}/track`);
      return;
    }
    if (customer) void loadOrder();
  }, [authLoading, customer, navigate, orderNumber]);

  const showCancelControl =
    Boolean(order && order.status !== 'cancelled' && order.status !== 'delivered');
  const canCancel = Boolean(
    order &&
      (order.can_cancel !== undefined
        ? order.can_cancel
        : order.status === 'order_placed' || order.status === 'order_confirmed')
  );

  const handleCancelOrder = async () => {
    if (!order) return;
    setCancelBusy(true);
    try {
      const updated = await apiFetch<OrderDetail>(
        `/api/v1/orders/${encodeURIComponent(order.order_number)}/cancel`,
        {
          method: 'POST',
          body: JSON.stringify({ reason: 'Cancelled by customer before processing' }),
        }
      );
      setOrder(updated);
      setCancelOpen(false);
      showToast('Order cancelled and stock restored.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to cancel order.', 'error');
    } finally {
      setCancelBusy(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12">
        <div className="card-surface h-72 animate-pulse bg-[var(--bg-subtle)]" />
      </div>
    );
  }

  if (!order) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-16 text-center">
        <h1 className="text-3xl font-bold">Order Not Found</h1>
        <Link to="/account" className="btn-primary mt-6">
          Back to My Orders
        </Link>
      </div>
    );
  }

  return (
    <>
      <SEOHead
        title={`Track Order ${order.order_number}`}
        description="Track live delivery progress and status updates for your Karnatik Organics order."
        canonicalPath={`/orders/${order.order_number}/track`}
        noIndex
      />

      <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8">
        <Link
          to="/account"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-[var(--brand-primary)] hover:underline"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to My Orders
        </Link>

        <div className="card-surface mt-4 p-6 sm:p-8">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-[var(--accent-earth)]">
                Delivery Progress
              </p>
              <h1 className="mt-1 text-3xl font-bold">{order.order_number}</h1>
              <p className="mt-1 text-sm text-[var(--text-muted)]">
                Placed on {new Date(order.created_at).toLocaleString('en-IN')} • Total:{' '}
                <strong className="text-[var(--text-primary)]">{formatInr(order.total_inr)}</strong>
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <OrderStatusBadge status={order.status} />
              <OrderStatusBadge status={order.payment_status} />
              {order.gps_verified && (
                <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2.5 py-1 text-xs font-semibold text-red-900">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  GPS Verified
                </span>
              )}
              {order.delivery_otp_verified_at && (
                <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2.5 py-1 text-xs font-semibold text-red-900">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  OTP Verified Delivery
                </span>
              )}
              <button
                type="button"
                onClick={() => window.print()}
                className="no-print btn-secondary px-3 py-1.5 text-xs"
              >
                <Printer className="h-3.5 w-3.5" />
                Print Summary
              </button>
              {showCancelControl &&
                (canCancel ? (
                  <button
                    type="button"
                    onClick={() => setCancelOpen(true)}
                    className="btn-danger px-3 py-1.5 text-xs"
                  >
                    <XCircle className="h-4 w-4" />
                    Cancel Order
                  </button>
                ) : (
                  <button
                    type="button"
                    disabled
                    aria-disabled="true"
                    title={
                      order.cancel_locked_reason ||
                      '24-hour free cancellation window has expired.'
                    }
                    className="inline-flex cursor-not-allowed items-center gap-1.5 rounded-full border border-slate-300 bg-slate-100 px-3 py-1.5 text-xs font-semibold text-slate-600 opacity-85"
                  >
                    <Lock className="h-3.5 w-3.5" />
                    Cancel Locked
                  </button>
                ))}
            </div>
          </div>

          {/* Customer Doorstep 6-Digit Delivery OTP Card (Flipkart / Amazon verification) */}
          {order.customer_delivery_otp &&
            order.status !== 'delivered' &&
            order.status !== 'cancelled' && (
              <div className="mt-4 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-red-300 bg-red-50/90 p-4 text-red-950 dark:border-red-800 dark:bg-red-950/60 dark:text-red-100">
                <div className="flex items-start gap-3">
                  <KeyRound className="mt-0.5 h-5 w-5 shrink-0 text-red-700 dark:text-red-300" />
                  <div>
                    <p className="text-xs font-bold uppercase tracking-wider">
                      Doorstep Delivery Verification OTP
                    </p>
                    <p className="mt-0.5 text-xs opacity-90">
                      Share this 6-digit OTP with our delivery person only when receiving your handmade soap parcel.
                    </p>
                  </div>
                </div>
                <div className="rounded-lg border border-red-400 bg-white px-4 py-2 font-mono text-2xl font-bold tracking-[0.3em] text-red-900 shadow-sm dark:bg-red-900 dark:text-white">
                  {order.customer_delivery_otp}
                </div>
              </div>
            )}

          {order.delivery_override_reason && (
            <div className="mt-4 rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-950">
              Completed via Super-Admin Override: {order.delivery_override_reason}
            </div>
          )}

          {/* 24-hour cancel window info / lock reason */}
          {showCancelControl && (
            <div className="mt-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-4 py-2.5 text-xs text-[var(--text-muted)]">
              {canCancel ? (
                <span>
                  Free cancellation is active within 24 hours of placing your order
                  {order.cancel_window_expires_at
                    ? ` (closes ${new Date(order.cancel_window_expires_at).toLocaleString('en-IN')})`
                    : ''}
                  .
                </span>
              ) : (
                <span className="font-medium text-amber-900">
                  <Lock className="mr-1 inline h-3.5 w-3.5" />
                  {order.cancel_locked_reason ||
                    'Cancellation is locked because the 24-hour window has ended or fulfillment has started.'}
                </span>
              )}
            </div>
          )}

          {/* Live Delivery Schedule, Stage, Location & Coupon Summary */}
          <div className="mt-5 grid gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3.5 text-xs">
              <p className="flex items-center gap-1.5 font-semibold text-[var(--text-muted)]">
                <Calendar className="h-3.5 w-3.5 text-[var(--brand-primary)]" />
                Delivery Date
              </p>
              <p className="mt-1 text-sm font-bold text-[var(--text-primary)]">
                {order.delivered_at
                  ? `Delivered ${new Date(order.delivered_at).toLocaleDateString('en-IN', {
                      day: 'numeric',
                      month: 'short',
                      year: 'numeric',
                    })}`
                  : order.expected_delivery_date
                    ? new Date(order.expected_delivery_date).toLocaleDateString('en-IN', {
                        day: 'numeric',
                        month: 'short',
                        year: 'numeric',
                      })
                    : 'Awaiting Confirmation'}
              </p>
            </div>

            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3.5 text-xs">
              <p className="flex items-center gap-1.5 font-semibold text-[var(--text-muted)]">
                <Truck className="h-3.5 w-3.5 text-[var(--brand-primary)]" />
                Dispatch Stage
              </p>
              <p className="mt-1 text-sm font-bold text-[var(--text-primary)]">
                {order.tracking_stage || formatOrderStatus(order.status)}
              </p>
            </div>

            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3.5 text-xs">
              <p className="flex items-center gap-1.5 font-semibold text-[var(--text-muted)]">
                <MapPin className="h-3.5 w-3.5 text-[var(--brand-primary)]" />
                Current Location
              </p>
              <p className="mt-1 text-sm font-bold text-[var(--text-primary)]">
                {order.tracking_location || 'Shivamogga Dispatch Studio'}
              </p>
            </div>
          </div>

          {order.shiprocket_awb_code && (
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-4 py-3 text-xs">
              <div>
                <p className="font-bold text-[var(--text-primary)]">
                  Courier AWB: <span className="font-mono">{order.shiprocket_awb_code}</span>
                  {order.shiprocket_courier_name ? ` (${order.shiprocket_courier_name})` : ''}
                </p>
                {order.shiprocket_tracking_status && (
                  <p className="mt-0.5 text-[var(--text-muted)]">
                    Courier Status: <strong>{order.shiprocket_tracking_status}</strong>
                  </p>
                )}
              </div>
              {order.shiprocket_tracking_url && (
                <a
                  href={order.shiprocket_tracking_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn-secondary px-3 py-1.5 text-xs"
                >
                  Track Courier
                </a>
              )}
            </div>
          )}

          <div className="mt-8">
            <OrderProgressTracker status={order.status} />
          </div>

          <div className="mt-10 grid gap-8 md:grid-cols-2">
            <div>
              <h2 className="text-xl font-bold">Status History</h2>
              <ol className="mt-4 space-y-3 border-l-2 border-[var(--border-subtle)] pl-4">
                {order.status_history.map((entry) => (
                  <li key={entry.id} className="text-sm">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="font-semibold">{formatOrderStatus(entry.status)}</p>
                      {entry.location && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-[var(--bg-subtle)] px-2 py-0.5 text-[11px] font-medium text-[var(--brand-primary)]">
                          <MapPin className="h-3 w-3" />
                          {entry.location}
                        </span>
                      )}
                    </div>
                    {entry.note && <p className="text-xs text-[var(--text-muted)]">{entry.note}</p>}
                    <p className="text-[11px] text-[var(--text-muted)]">
                      {new Date(entry.created_at).toLocaleString('en-IN')}
                    </p>
                  </li>
                ))}
              </ol>
            </div>

            <div>
              <h2 className="text-xl font-bold">Items &amp; Address</h2>
              <ul className="mt-3 divide-y divide-[var(--border-subtle)] text-sm">
                {order.items.map((item) => (
                  <li key={item.id} className="flex justify-between py-2">
                    <span>
                      {item.product_name_snapshot} × {item.quantity}
                    </span>
                    <span className="font-semibold">{formatInr(item.line_total_inr)}</span>
                  </li>
                ))}
              </ul>
              {order.coupon_code && (
                <p className="mt-2 flex items-center justify-between rounded-lg bg-red-50 px-3 py-1.5 text-xs text-red-900">
                  <span className="inline-flex items-center gap-1 font-semibold">
                    <Tag className="h-3.5 w-3.5" />
                    Coupon {order.coupon_code} ({order.coupon_discount_percent || '0'}%)
                  </span>
                  <strong>-{formatInr(order.discount_inr || '0.00')}</strong>
                </p>
              )}
              <div className="mt-4 rounded-xl bg-[var(--bg-subtle)] p-4 text-xs text-[var(--text-muted)]">
                <p className="font-semibold text-[var(--text-primary)]">
                  {order.shipping_address_snapshot.recipient_name}
                </p>
                <p>
                  {order.shipping_address_snapshot.address_line1},{' '}
                  {order.shipping_address_snapshot.city}, {order.shipping_address_snapshot.state} —{' '}
                  {order.shipping_address_snapshot.postal_code}
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>

      <ConfirmModal
        open={cancelOpen}
        title="Cancel this order?"
        message="This will cancel your order immediately and restore reserved soap stock. Orders already in processing or shipped cannot be cancelled here."
        confirmLabel="Yes, Cancel Order"
        danger
        loading={cancelBusy}
        onConfirm={() => void handleCancelOrder()}
        onCancel={() => setCancelOpen(false)}
      />
    </>
  );
}
