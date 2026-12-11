import { CheckCircle2, Clock, PackageCheck, Truck, XCircle } from 'lucide-react';

const STATUS_LABELS: Record<string, string> = {
  order_placed: 'Order Placed',
  order_confirmed: 'Order Confirmed',
  processing: 'Processing',
  shipped: 'Shipped',
  out_for_delivery: 'Out for Delivery',
  delivered: 'Delivered',
  cancelled: 'Cancelled',
  pending_collection: 'COD Pending Collection',
  verification_pending: 'Verification Pending',
  paid: 'Paid',
  failed: 'Failed',
  refunded: 'Refunded',
};

export function formatOrderStatus(status: string): string {
  return STATUS_LABELS[status] || status.replace(/_/g, ' ');
}

export function OrderStatusBadge({ status }: { status: string }) {
  const tone =
    status === 'delivered' || status === 'paid'
      ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200'
      : status === 'cancelled' || status === 'failed'
      ? 'bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200'
      : status === 'verification_pending' || status === 'pending_collection'
      ? 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200'
      : 'bg-[var(--accent-pastel)] text-[var(--brand-primary)]';

  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${tone}`}>
      {formatOrderStatus(status)}
    </span>
  );
}

const STEPS = [
  { key: 'order_placed', label: 'Order Placed', Icon: Clock },
  { key: 'order_confirmed', label: 'Order Confirmed', Icon: CheckCircle2 },
  { key: 'processing', label: 'Processing', Icon: PackageCheck },
  { key: 'shipped', label: 'Shipped', Icon: Truck },
  { key: 'out_for_delivery', label: 'Out for Delivery', Icon: Truck },
  { key: 'delivered', label: 'Delivered', Icon: CheckCircle2 },
];

export function OrderProgressTracker({ status }: { status: string }) {
  if (status === 'cancelled') {
    return (
      <div className="flex items-center gap-3 rounded-xl border border-red-300 bg-red-50 p-4 text-sm text-red-900 dark:border-red-900 dark:bg-red-950/60 dark:text-red-200">
        <XCircle className="h-5 w-5 shrink-0" />
        <div>
          <p className="font-semibold">Order Cancelled</p>
          <p className="text-xs opacity-80">
            This order has been cancelled and reserved inventory has been restored.
          </p>
        </div>
      </div>
    );
  }

  const currentIdx = Math.max(
    0,
    STEPS.findIndex((s) => s.key === status)
  );

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
      {STEPS.map((step, idx) => {
        const done = idx <= currentIdx;
        const Icon = step.Icon;
        return (
          <div
            key={step.key}
            className={`flex flex-col items-center rounded-xl border p-3 text-center transition-colors ${
              done
                ? 'border-[var(--brand-primary)] bg-[var(--accent-pastel)]/60 text-[var(--text-primary)]'
                : 'border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-muted)] opacity-70'
            }`}
          >
            <Icon
              className={`h-5 w-5 ${done ? 'text-[var(--brand-primary)]' : 'text-[var(--text-muted)]'}`}
            />
            <span className="mt-2 text-xs font-semibold">{step.label}</span>
          </div>
        );
      })}
    </div>
  );
}
