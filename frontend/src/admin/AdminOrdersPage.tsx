import React, { useEffect, useState } from 'react';
import { Eye, KeyRound, Printer, Search, ShieldCheck } from 'lucide-react';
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
  out_for_delivery: [],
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
  const [deliveryDate, setDeliveryDate] = useState('');
  const [trackingStage, setTrackingStage] = useState('');
  const [trackingLocation, setTrackingLocation] = useState('');
  const [statusNote, setStatusNote] = useState('');
  const [paymentStatus, setPaymentStatus] = useState('');
  const [overrideMode, setOverrideMode] = useState(false);
  const [overrideReason, setOverrideReason] = useState('');
  const [reconData, setReconData] = useState<{
    healthy: boolean;
    checked_orders: number;
    checked_payments: number;
    paid_orders_without_paid_payment: Array<{ order_number: string }>;
    orders_with_multiple_paid_payments: Array<{ order_number: string; paid_payment_count: number }>;
    paid_payments_on_unpaid_or_cancelled_orders: Array<{ order_number: string }>;
    active_orders_without_payment: Array<{ order_number: string }>;
    orphan_payment_count: number;
  } | null>(null);
  const [reconBusy, setReconBusy] = useState(false);

  const runReconciliationCheck = async () => {
    setReconBusy(true);
    try {
      const res = await apiFetch<typeof reconData>('/api/v1/admin/orders/reconciliation');
      setReconData(res);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to run payment check.', 'error');
    } finally {
      setReconBusy(false);
    }
  };
  const [busy, setBusy] = useState(false);

  const canUpdate = hasPermission('orders.update');
  const canOverrideOtp = hasPermission('delivery.otp_override');

  const getNextOptions = (status: string): string[] => {
    if (status === 'out_for_delivery') {
      return canOverrideOtp ? ['delivered'] : [];
    }
    return NEXT_STATUS_OPTIONS[status] || [];
  };

  const defaultFutureDateInput = () => {
    const d = new Date(Date.now() + 5 * 86400 * 1000);
    return d.toISOString().slice(0, 10);
  };

  const loadOrders = async () => {
    const qs = new URLSearchParams();
    if (statusFilter) qs.set('status', statusFilter);
    if (search.trim()) qs.set('search', search.trim());
    const rows = await apiFetch<OrderSummary[]>(`/api/v1/admin/orders?${qs.toString()}`);
    setOrders(Array.isArray(rows) ? rows : []);
  };

  useEffect(() => {
    void loadOrders();
  }, [statusFilter]);

  const syncSelectedOrder = (detail: OrderDetail) => {
    setSelected(detail);
    setNewStatus(getNextOptions(detail.status)[0] || '');
    setDeliveryDate(
      detail.expected_delivery_date
        ? detail.expected_delivery_date.slice(0, 10)
        : defaultFutureDateInput(),
    );
    setTrackingStage(detail.tracking_stage || '');
    setTrackingLocation(detail.tracking_location || '');
    setStatusNote('');
    setPaymentStatus(detail.payment_status);
    setOverrideMode(false);
    setOverrideReason('');
  };

  const openOrder = async (id: string) => {
    const detail = await apiFetch<OrderDetail>(`/api/v1/admin/orders/${id}`);
    syncSelectedOrder(detail);
  };

  const handleStatusUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !newStatus) return;
    if (newStatus === 'delivered' && !overrideMode) {
      showToast('Enable Super-Admin Override to mark this order delivered.', 'error');
      return;
    }
    setBusy(true);
    try {
      const payload: Record<string, unknown> = {
        status: newStatus,
        note: statusNote.trim() || null,
        tracking_stage: trackingStage.trim() || null,
        tracking_location: trackingLocation.trim() || null,
      };
      if (deliveryDate) {
        payload.expected_delivery_date = `${deliveryDate}T18:00:00Z`;
      }
      if (newStatus === 'delivered' && overrideMode) {
        payload.override_reason = overrideReason.trim();
      }
      const updated = await apiFetch<OrderDetail>(`/api/v1/admin/orders/${selected.id}/status`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      });
      syncSelectedOrder(updated);
      await loadOrders();
      showToast(
        newStatus === 'order_confirmed'
          ? 'OK! Order confirmed with delivery date. Customer notified.'
          : 'Order tracking updated & customer notified.',
        'success',
      );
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
      syncSelectedOrder(updated);
      await loadOrders();
      showToast('Payment status updated.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Payment update failed.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleRefundOrder = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ refund_id: string; mock_mode?: boolean }>(
        `/api/v1/admin/orders/${selected.id}/refund`,
        {
          method: 'POST',
          body: JSON.stringify({ reason: 'Refunded by administrator' }),
        },
      );
      await openOrder(selected.id);
      await loadOrders();
      showToast(
        `Refund processed (${res.refund_id})${res.mock_mode ? ' [mock]' : ''}.`,
        'success',
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Refund failed.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleShiprocketAction = async (action: 'create' | 'awb' | 'cancel' | 'track') => {
    if (!selected) return;
    setBusy(true);
    try {
      if (action === 'track') {
        const res = await apiFetch<{ current_status: string; mock_mode?: boolean }>(
          `/api/v1/orders/${encodeURIComponent(selected.order_number)}/shiprocket/track`,
        );
        showToast(
          `Shiprocket status: ${res.current_status}${res.mock_mode ? ' [mock]' : ''}`,
          'info',
        );
      } else {
        const res = await apiFetch<{ status?: string; awb_code?: string; mock_mode?: boolean }>(
          `/api/v1/admin/orders/${selected.id}/shiprocket/${action}`,
          { method: 'POST' },
        );
        showToast(
          action === 'awb'
            ? `AWB assigned: ${res.awb_code}${res.mock_mode ? ' [mock]' : ''}`
            : `Shiprocket ${action}: ${res.status || 'OK'}${res.mock_mode ? ' [mock]' : ''}`,
          'success',
        );
      }
      await openOrder(selected.id);
      await loadOrders();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Shiprocket action failed.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const nextStatusChoices = selected ? getNextOptions(selected.status) : [];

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
        <button
          type="button"
          disabled={reconBusy}
          onClick={() => void runReconciliationCheck()}
          className="btn-secondary px-3.5 py-2 text-xs"
        >
          {reconBusy ? 'Checking...' : 'Payment Safety Check'}
        </button>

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

      {reconData && (
        <div
          className={`mt-4 rounded-xl border p-4 text-xs ${
            reconData.healthy
              ? 'border-red-300 bg-red-50/80 text-red-950 dark:border-red-800 dark:bg-red-950/40 dark:text-red-100'
              : 'border-red-300 bg-red-50/80 text-red-950 dark:border-red-800 dark:bg-red-950/40 dark:text-red-100'
          }`}
        >
          <p className="font-bold">
            {reconData.healthy
              ? `✅ Payment Safety Check Passed — ${reconData.checked_orders} orders and ${reconData.checked_payments} payments match cleanly.`
              : `⚠️ Mismatch Detected — review orders/payments below (${reconData.checked_orders} orders checked).`}
          </p>
          {!reconData.healthy && (
            <ul className="mt-2 list-disc pl-5 space-y-1">
              {reconData.orders_with_multiple_paid_payments.map((x) => (
                <li key={`dup-${x.order_number}`}>
                  Duplicate paid records on <strong>{x.order_number}</strong> ({x.paid_payment_count})
                </li>
              ))}
              {reconData.paid_orders_without_paid_payment.map((x) => (
                <li key={`nopay-${x.order_number}`}>
                  Paid order missing paid payment record: <strong>{x.order_number}</strong>
                </li>
              ))}
              {reconData.paid_payments_on_unpaid_or_cancelled_orders.map((x) => (
                <li key={`bad-${x.order_number}`}>
                  Paid payment on unpaid/cancelled order: <strong>{x.order_number}</strong>
                </li>
              ))}
              {reconData.active_orders_without_payment.map((x) => (
                <li key={`miss-${x.order_number}`}>
                  Active order has no payment record: <strong>{x.order_number}</strong>
                </li>
              ))}
              {reconData.orphan_payment_count > 0 && (
                <li>{reconData.orphan_payment_count} orphan payment row(s) with no matching order.</li>
              )}
            </ul>
          )}
        </div>
      )}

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
          <div className="card-surface max-h-[90dvh] w-full max-w-3xl overflow-y-auto p-6">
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
                <p className="font-bold">Financial &amp; Delivery Summary</p>
                <p className="mt-1">Subtotal: {formatInr(selected.subtotal_inr)}</p>
                {Number.parseFloat(selected.discount_inr || '0') > 0 && (
                  <p className="text-red-700 dark:text-red-400">
                    Discount ({selected.coupon_code || 'Promo'}): -{formatInr(selected.discount_inr || '0')}
                  </p>
                )}
                <p>Shipping: {formatInr(selected.shipping_charge_inr)}</p>
                <p className="font-bold text-[var(--brand-primary)]">
                  Final Total: {formatInr(selected.total_inr)}
                </p>
                <p className="mt-1 text-xs">
                  Method: {selected.payment_method.toUpperCase()} • Status:{' '}
                  {formatOrderStatus(selected.payment_status)}
                </p>
                {selected.expected_delivery_date && (
                  <p className="mt-1 text-xs font-semibold text-[var(--brand-primary)]">
                    Expected Delivery:{' '}
                    {new Date(selected.expected_delivery_date).toLocaleDateString('en-IN')}
                  </p>
                )}
                {selected.tracking_location && (
                  <p className="text-xs text-[var(--text-muted)]">
                    Checkpoint: {selected.tracking_stage} — {selected.tracking_location}
                  </p>
                )}
                <p className="mt-1 text-xs">
                  GPS Verified: <strong>{selected.gps_verified ? 'Yes' : 'PIN Only'}</strong>
                </p>
                {selected.payments[0]?.reference_id && (
                  <p className="text-xs">Ref / UTR: {selected.payments[0].reference_id}</p>
                )}
                <div className="mt-2 flex flex-wrap gap-1.5 text-[11px]">
                  {selected.delivery_otp_verified_at ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2 py-0.5 font-semibold text-red-900">
                      <ShieldCheck className="h-3 w-3" />
                      OTP Verified Delivery
                    </span>
                  ) : selected.delivery_otp_ready ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 font-semibold text-amber-900">
                      <KeyRound className="h-3 w-3" />
                      Customer Delivery OTP Active
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full bg-slate-200 px-2 py-0.5 font-semibold text-slate-800">
                      OTP Not Yet Issued
                    </span>
                  )}
                </div>
                {selected.delivery_override_reason && (
                  <p className="mt-1 text-[11px] text-amber-800">
                    Override Note: {selected.delivery_override_reason}
                  </p>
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
              <div className="no-print mt-6 space-y-5 border-t border-[var(--border-subtle)] pt-5">
                <div className="grid gap-4 sm:grid-cols-2">
                  {nextStatusChoices.length > 0 && (
                    <form onSubmit={handleStatusUpdate} className="space-y-2.5">
                      <p className="text-xs font-bold uppercase text-[var(--text-muted)]">
                        {newStatus === 'order_confirmed'
                          ? 'Confirm Order & Set Delivery Date'
                          : 'Update Packing / Location & Tracking'}
                      </p>
                      <select
                        value={newStatus}
                        onChange={(e) => setNewStatus(e.target.value)}
                        className="input-field text-sm"
                      >
                        {nextStatusChoices.map((opt) => (
                          <option key={opt} value={opt}>
                            {formatOrderStatus(opt)}
                          </option>
                        ))}
                      </select>
                      {newStatus === 'delivered' && canOverrideOtp && (
                        <div className="space-y-2 rounded-lg border border-amber-300 bg-amber-50 p-2.5 text-xs">
                          <label className="flex items-center gap-2 font-semibold text-amber-950">
                            <input
                              type="checkbox"
                              checked={overrideMode}
                              onChange={(e) => setOverrideMode(e.target.checked)}
                            />
                            Super-Admin Override (Complete without customer OTP)
                          </label>
                          {overrideMode && (
                            <input
                              type="text"
                              required
                              minLength={5}
                              placeholder="Reason for OTP override (required, >=5 chars)"
                              value={overrideReason}
                              onChange={(e) => setOverrideReason(e.target.value)}
                              className="input-field text-xs"
                            />
                          )}
                        </div>
                      )}
                      <div>
                        <label className="block text-[11px] font-semibold">
                          Expected Delivery Date {newStatus === 'order_confirmed' ? '*' : '(Optional)'}
                        </label>
                        <input
                          type="date"
                          required={newStatus === 'order_confirmed'}
                          value={deliveryDate}
                          onChange={(e) => setDeliveryDate(e.target.value)}
                          className="input-field mt-1 text-sm"
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label className="block text-[11px] font-semibold">
                          Tracking Stage Label (Quick Pick or Custom)
                        </label>
                        <div className="flex flex-wrap gap-1">
                          {['Order Confirmed', 'Packed', 'Ready for Pickup', 'Shipped', 'Out for Delivery'].map((lbl) => (
                            <button
                              key={lbl}
                              type="button"
                              onClick={() => setTrackingStage(lbl)}
                              className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold transition-colors ${
                                trackingStage === lbl
                                  ? 'border-[var(--brand-primary)] bg-[var(--brand-primary)] text-white'
                                  : 'border-[var(--border-subtle)] hover:bg-[var(--bg-subtle)]'
                              }`}
                            >
                              {lbl}
                            </button>
                          ))}
                        </div>
                        <input
                          type="text"
                          placeholder="Custom label (e.g. Packed, Ready)"
                          value={trackingStage}
                          onChange={(e) => setTrackingStage(e.target.value)}
                          className="input-field text-sm"
                        />
                      </div>
                      <input
                        type="text"
                        placeholder="Location / note (optional)"
                        value={trackingLocation}
                        onChange={(e) => setTrackingLocation(e.target.value)}
                        className="input-field text-sm"
                      />
                      <input
                        type="text"
                        placeholder="Customer notification note (optional)"
                        value={statusNote}
                        onChange={(e) => setStatusNote(e.target.value)}
                        className="input-field text-sm"
                      />
                      <button type="submit" disabled={busy} className="btn-primary w-full text-xs">
                        {newStatus === 'order_confirmed'
                          ? 'Confirm Order & Notify Customer'
                          : 'Update Tracking & Notify Customer'}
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
                    {selected.payment_status === 'paid' && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void handleRefundOrder()}
                        className="btn-danger w-full text-xs"
                      >
                        Issue Refund (Razorpay / Mock)
                      </button>
                    )}
                    {selected.razorpay_payment_id && (
                      <p className="text-[11px] text-[var(--text-muted)]">
                        Razorpay Payment ID: <code className="font-mono">{selected.razorpay_payment_id}</code>
                      </p>
                    )}
                    {selected.razorpay_refund_id && (
                      <p className="text-[11px] text-[var(--text-muted)]">
                        Refund ID: <code className="font-mono">{selected.razorpay_refund_id}</code>
                      </p>
                    )}

                    <div className="mt-4 space-y-2 border-t border-[var(--border-subtle)] pt-3">
                      <p className="text-xs font-bold uppercase text-[var(--text-muted)]">
                        Shiprocket Courier (Mock Mode if Keys Blank)
                      </p>
                      {selected.shiprocket_shipment_id && (
                        <p className="text-[11px] text-[var(--text-muted)]">
                          Shipment: <code className="font-mono">{selected.shiprocket_shipment_id}</code>
                          {selected.shiprocket_awb_code ? ` • AWB: ${selected.shiprocket_awb_code}` : ''}
                          {selected.shiprocket_tracking_status ? ` • ${selected.shiprocket_tracking_status}` : ''}
                        </p>
                      )}
                      <div className="flex flex-wrap gap-2">
                        {!selected.shiprocket_shipment_id && selected.status !== 'cancelled' && (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => void handleShiprocketAction('create')}
                            className="btn-secondary px-3 py-1.5 text-xs"
                          >
                            Create Shipment
                          </button>
                        )}
                        {selected.shiprocket_shipment_id && !selected.shiprocket_awb_code && (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => void handleShiprocketAction('awb')}
                            className="btn-secondary px-3 py-1.5 text-xs"
                          >
                            Generate AWB
                          </button>
                        )}
                        {selected.shiprocket_awb_code && (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => void handleShiprocketAction('track')}
                            className="btn-secondary px-3 py-1.5 text-xs"
                          >
                            Refresh Tracking
                          </button>
                        )}
                        {selected.shiprocket_order_id && selected.shiprocket_tracking_status !== 'Cancelled' && (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => void handleShiprocketAction('cancel')}
                            className="btn-danger px-3 py-1.5 text-xs"
                          >
                            Cancel Shipment
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            <div className="mt-6">
              <h3 className="text-sm font-bold">Status History</h3>
              <ul className="mt-2 space-y-1.5 text-xs text-[var(--text-muted)]">
                {selected.status_history.map((h) => (
                  <li key={h.id}>
                    <strong>{formatOrderStatus(h.status)}</strong>
                    {h.location ? ` (${h.location})` : ''} — {h.note || 'Updated'} (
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
