import React, { useEffect, useState } from 'react';
import { Eye, Printer, Search } from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { OrderStatusBadge, formatOrderStatus } from '../components/OrderStatusBadge';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useToast } from '../context/ToastContext';
import type { OrderDetail, OrderSummary } from '../types';
import { AdminLayout } from './AdminLayout';

const NEXT_STATUS_OPTIONS: Record<string, string[]> = {
  order_placed: ['order_confirmed', 'cancelled'],
  order_confirmed: ['processing', 'cancelled'],
  processing: ['shipped', 'cancelled'],
  shipped: ['out_for_delivery'],
  out_for_delivery: ['delivered'],
  delivered: [],
  cancelled: [],
};

export function AdminOrdersPage() {
  const { hasPermission } = useAdminAuth();
  const { showToast } = useToast();

  const [orders, setOrders] = useState<OrderSummary[]>([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');
  const [selected, setSelected] = useState<OrderDetail | null>(null);
  const [newStatus, setNewStatus] = useState('');
  const [statusNote, setStatusNote] = useState('');
  const [paymentStatus, setPaymentStatus] = useState('');
  const [busy, setBusy] = useState(false);

  const loadOrders = async () => {
    const qs = new URLSearchParams();
    if (statusFilter) qs.set('status', statusFilter);
    if (search.trim()) qs.set('search', search.trim());
    const rows = await apiFetch<OrderSummary[]>(`/api/v1/admin/orders?${qs.toString()}`);
    setOrders(rows);
  };

  useEffect(() => {
    void loadOrders();
  }, [statusFilter]);

  const openOrder = async (id: string) => {
    const detail = await apiFetch<OrderDetail>(`/api/v1/admin/orders/${id}`);
    setSelected(detail);
    setNewStatus(NEXT_STATUS_OPTIONS[detail.status]?.[0] || '');
    setStatusNote('');
    setPaymentStatus(detail.payment_status);
  };

  const handleStatusUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !newStatus) return;
    setBusy(true);
    try {
      const updated = await apiFetch<OrderDetail>(`/api/v1/admin/orders/${selected.id}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status: newStatus, note: statusNote.trim() || null }),
      });
      setSelected(updated);
      setNewStatus(NEXT_STATUS_OPTIONS[updated.status]?.[0] || '');
      setStatusNote('');
      await loadOrders();
      showToast('Order status updated.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Status update failed.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handlePaymentUpdate = async () => {
    if (!selected || !paymentStatus) return;
    setBusy(true);
    try {
      const updated = await apiFetch<OrderDetail>(`/api/v1/admin/orders/${selected.id}/payment`, {
        method: 'PATCH',
        body: JSON.stringify({ payment_status: paymentStatus }),
      });
      setSelected(updated);
      await loadOrders();
      showToast('Payment status updated.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Payment update failed.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const canUpdate = hasPermission('orders.update');

  return (
    <AdminLayout>
      <SEOHead
        title="Admin — Orders"
        description="Manage customer orders, delivery statuses, and payment verification."
        canonicalPath="/admin/orders"
        noIndex
      />

      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-bold">Order Management</h1>

        <div className="flex flex-wrap gap-2">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void loadOrders();
            }}
            className="flex gap-2"
          >
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Order #, name, mobile..."
                className="input-field pl-9 text-sm"
              />
            </div>
            <button type="submit" className="btn-primary px-4">
              Search
            </button>
          </form>

          <select
            aria-label="Filter by order status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="input-field w-auto text-sm"
          >
            <option value="">All Statuses</option>
            {[
              'order_placed',
              'order_confirmed',
              'processing',
              'shipped',
              'out_for_delivery',
              'delivered',
              'cancelled',
            ].map((s) => (
              <option key={s} value={s}>
                {formatOrderStatus(s)}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="card-surface mt-6 overflow-x-auto p-4">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-[var(--border-subtle)] text-xs uppercase text-[var(--text-muted)]">
            <tr>
              <th className="py-2 pr-4">Order #</th>
              <th className="py-2 pr-4">Customer</th>
              <th className="py-2 pr-4">Amount</th>
              <th className="py-2 pr-4">Payment</th>
              <th className="py-2 pr-4">Delivery Status</th>
              <th className="py-2 pr-4">Date</th>
              <th className="py-2 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-subtle)]">
            {orders.length === 0 ? (
              <tr>
                <td colSpan={7} className="py-8 text-center text-[var(--text-muted)]">
                  No orders found.
                </td>
              </tr>
            ) : (
              orders.map((ord) => (
                <tr key={ord.id}>
                  <td className="py-3 pr-4 font-semibold">{ord.order_number}</td>
                  <td className="py-3 pr-4">
                    <p>{ord.customer_name_snapshot}</p>
                    <p className="text-xs text-[var(--text-muted)]">{ord.customer_mobile_snapshot}</p>
                  </td>
                  <td className="py-3 pr-4 font-semibold">{formatInr(ord.total_inr)}</td>
                  <td className="py-3 pr-4">
                    <OrderStatusBadge status={ord.payment_status} />
                  </td>
                  <td className="py-3 pr-4">
                    <OrderStatusBadge status={ord.status} />
                  </td>
                  <td className="py-3 pr-4 text-xs text-[var(--text-muted)]">
                    {new Date(ord.created_at).toLocaleDateString('en-IN')}
                  </td>
                  <td className="py-3 text-right">
                    <button
                      type="button"
                      onClick={() => void openOrder(ord.id)}
                      className="btn-secondary px-2.5 py-1 text-xs"
                    >
                      <Eye className="h-3.5 w-3.5" />
                      Manage
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {selected && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
        >
          <div className="card-surface max-h-[90vh] w-full max-w-3xl overflow-y-auto p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <h2 className="text-2xl font-bold">{selected.order_number}</h2>
                <p className="text-xs text-[var(--text-muted)]">
                  {selected.customer_name_snapshot} ({selected.customer_email_snapshot} •{' '}
                  {selected.customer_mobile_snapshot})
                </p>
              </div>
              <div className="no-print flex gap-2">
                <button
                  type="button"
                  onClick={() => window.print()}
                  className="btn-secondary px-3 py-1 text-xs"
                >
                  <Printer className="h-3.5 w-3.5" />
                  Print
                </button>
                <button
                  type="button"
                  onClick={() => setSelected(null)}
                  className="btn-secondary px-3 py-1 text-xs"
                >
                  Close
                </button>
              </div>
            </div>

            <div className="mt-5 grid gap-5 sm:grid-cols-2 text-sm">
              <div className="rounded-xl bg-[var(--bg-subtle)] p-4">
                <p className="font-bold">Shipping Address</p>
                <p className="mt-1">{selected.shipping_address_snapshot.recipient_name}</p>
                <p className="text-[var(--text-muted)]">
                  {selected.shipping_address_snapshot.address_line1}
                  {selected.shipping_address_snapshot.address_line2
                    ? `, ${selected.shipping_address_snapshot.address_line2}`
                    : ''}
                </p>
                <p className="text-[var(--text-muted)]">
                  {selected.shipping_address_snapshot.city},{' '}
                  {selected.shipping_address_snapshot.state} —{' '}
                  {selected.shipping_address_snapshot.postal_code}
                </p>
                <p className="text-xs text-[var(--text-muted)]">
                  Mobile: {selected.shipping_address_snapshot.mobile_number}
                </p>
              </div>

              <div className="rounded-xl bg-[var(--bg-subtle)] p-4">
                <p className="font-bold">Financial Summary</p>
                <p className="mt-1">Subtotal: {formatInr(selected.subtotal_inr)}</p>
                <p>Shipping: {formatInr(selected.shipping_charge_inr)}</p>
                <p className="font-bold text-[var(--brand-primary)]">
                  Final Total: {formatInr(selected.total_inr)}
                </p>
                <p className="mt-1 text-xs">
                  Method: {selected.payment_method.toUpperCase()} • Status:{' '}
                  {formatOrderStatus(selected.payment_status)}
                </p>
                {selected.payments[0]?.reference_id && (
                  <p className="text-xs">Ref / UTR: {selected.payments[0].reference_id}</p>
                )}
              </div>
            </div>

            <div className="mt-5">
              <h3 className="font-bold">Ordered Items</h3>
              <ul className="mt-2 divide-y divide-[var(--border-subtle)] text-sm">
                {selected.items.map((i) => (
                  <li key={i.id} className="flex justify-between py-2">
                    <span>
                      {i.product_name_snapshot} ({i.weight_grams_snapshot}g) × {i.quantity} @{' '}
                      {formatInr(i.unit_price_inr)}
                    </span>
                    <span className="font-semibold">{formatInr(i.line_total_inr)}</span>
                  </li>
                ))}
              </ul>
            </div>

            {canUpdate && (
              <div className="no-print mt-6 grid gap-4 border-t border-[var(--border-subtle)] pt-5 sm:grid-cols-2">
                {NEXT_STATUS_OPTIONS[selected.status]?.length > 0 && (
                  <form onSubmit={handleStatusUpdate} className="space-y-2.5">
                    <p className="text-xs font-bold uppercase text-[var(--text-muted)]">
                      Update Delivery Status
                    </p>
                    <select
                      value={newStatus}
                      onChange={(e) => setNewStatus(e.target.value)}
                      className="input-field text-sm"
                    >
                      {NEXT_STATUS_OPTIONS[selected.status].map((opt) => (
                        <option key={opt} value={opt}>
                          {formatOrderStatus(opt)}
                        </option>
                      ))}
                    </select>
                    <input
                      type="text"
                      placeholder="Optional tracking / courier note"
                      value={statusNote}
                      onChange={(e) => setStatusNote(e.target.value)}
                      className="input-field text-sm"
                    />
                    <button type="submit" disabled={busy} className="btn-primary w-full text-xs">
                      Apply Status Change
                    </button>
                  </form>
                )}

                <div className="space-y-2.5">
                  <p className="text-xs font-bold uppercase text-[var(--text-muted)]">
                    Verify Payment Status
                  </p>
                  <select
                    value={paymentStatus}
                    onChange={(e) => setPaymentStatus(e.target.value)}
                    className="input-field text-sm"
                  >
                    {[
                      'pending_collection',
                      'verification_pending',
                      'paid',
                      'failed',
                      'refunded',
                    ].map((ps) => (
                      <option key={ps} value={ps}>
                        {formatOrderStatus(ps)}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handlePaymentUpdate()}
                    className="btn-secondary w-full text-xs"
                  >
                    Update Payment Status
                  </button>
                </div>
              </div>
            )}

            <div className="mt-6">
              <h3 className="text-sm font-bold">Status History</h3>
              <ul className="mt-2 space-y-1.5 text-xs text-[var(--text-muted)]">
                {selected.status_history.map((h) => (
                  <li key={h.id}>
                    <strong>{formatOrderStatus(h.status)}</strong> — {h.note || 'Updated'} (
                    {new Date(h.created_at).toLocaleString('en-IN')})
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </AdminLayout>
  );
}
