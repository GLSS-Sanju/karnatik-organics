import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, XCircle } from 'lucide-react';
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

  const canCancel =
    order && (order.status === 'order_placed' || order.status === 'order_confirmed');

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
              {canCancel && (
                <button
                  type="button"
                  onClick={() => setCancelOpen(true)}
                  className="btn-danger px-3 py-1.5 text-xs"
                >
                  <XCircle className="h-4 w-4" />
                  Cancel Order
                </button>
              )}
            </div>
          </div>

          <div className="mt-8">
            <OrderProgressTracker status={order.status} />
          </div>

          <div className="mt-10 grid gap-8 md:grid-cols-2">
            <div>
              <h2 className="text-xl font-bold">Status History</h2>
              <ol className="mt-4 space-y-3 border-l-2 border-[var(--border-subtle)] pl-4">
                {order.status_history.map((entry) => (
                  <li key={entry.id} className="text-sm">
                    <p className="font-semibold">{formatOrderStatus(entry.status)}</p>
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
