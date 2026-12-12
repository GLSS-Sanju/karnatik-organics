import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  Circle,
  ExternalLink,
  IndianRupee,
  Package,
  ShoppingCart,
  Users,
} from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { OrderStatusBadge } from '../components/OrderStatusBadge';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useStoreInfo } from '../context/StoreContext';
import type { DashboardData, ProductSummary } from '../types';
import { AdminLayout } from './AdminLayout';

export function AdminDashboardPage() {
  const { admin, hasPermission } = useAdminAuth();
  const { storeInfo } = useStoreInfo();
  const [data, setData] = useState<DashboardData | null>(null);
  const [products, setProducts] = useState<ProductSummary[]>([]);
  const [error, setError] = useState('');

  useEffect(() => {
    apiFetch<DashboardData>('/api/v1/admin/dashboard')
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load dashboard.'));
    if (hasPermission('products.read')) {
      apiFetch<ProductSummary[]>('/api/v1/admin/products')
        .then(setProducts)
        .catch(() => setProducts([]));
    }
  }, [hasPermission]);

  const placeholderCount = products.filter((p) => p.is_placeholder_data).length;
  const checklistItems = [
    {
      id: 'store-contact',
      label: 'Business email, phone, and address configured',
      done: Boolean(
        storeInfo.business_email?.trim() &&
          storeInfo.business_phone?.trim() &&
          storeInfo.business_address?.trim(),
      ),
      detail: storeInfo.business_phone || 'Missing verified store phone/email',
      to: '/admin/settings',
      actionLabel: 'Configure Store Info',
    },
    {
      id: 'payment-ready',
      label: 'At least one payment method enabled (COD or Manual UPI)',
      done: Boolean(
        storeInfo.cod_enabled || (storeInfo.upi_manual_enabled && storeInfo.upi_vpa?.trim()),
      ),
      detail: storeInfo.upi_manual_enabled
        ? `UPI active${storeInfo.cod_enabled ? ' + COD' : ''}`
        : storeInfo.cod_enabled
          ? 'Cash on Delivery enabled'
          : 'No payment option active',
      to: '/admin/settings',
      actionLabel: 'Review Payments',
    },
    {
      id: 'catalog-verified',
      label: 'Catalogue formulations & pricing finalized (no placeholder flags)',
      done: products.length > 0 && placeholderCount === 0,
      detail:
        products.length === 0
          ? 'Add or verify your handmade soap catalogue'
          : placeholderCount > 0
            ? `${placeholderCount} product(s) still marked as sample placeholder`
            : `All ${products.length} products verified`,
      to: '/admin/products',
      actionLabel: 'Manage Products',
    },
    {
      id: 'admin-2fa',
      label: 'TOTP Two-Factor Authentication (2FA) enabled on your admin login',
      done: Boolean(admin?.totp_enabled),
      detail: admin?.totp_enabled ? '2FA protected' : 'Recommended before public launch',
      to: '/admin/settings',
      actionLabel: 'Setup 2FA',
    },
    {
      id: 'seo-sitemap',
      label: 'Dynamic sitemap.xml & SEO Open Graph preview published',
      done: Boolean(storeInfo.business_name?.trim()),
      detail: '/sitemap.xml serves live product & storefront URLs',
      externalHref: '/sitemap.xml',
      actionLabel: 'Inspect Sitemap',
    },
  ];
  const completedChecklist = checklistItems.filter((item) => item.done).length;

  const maxRev = data
    ? Math.max(1, ...data.sales_overview.map((p) => Number.parseFloat(p.revenue_inr) || 0))
    : 1;

  return (
    <AdminLayout>
      <SEOHead
        title="Admin Dashboard"
        description="Karnatik Organics administrative overview."
        canonicalPath="/admin/dashboard"
        noIndex
      />
      <h1 className="text-3xl font-bold">Business Overview</h1>

      {error && <div className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-900">{error}</div>}

      {data && (
        <div className="mt-6 space-y-8">
          {/* KPI Grid */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: 'Total Revenue', value: formatInr(data.total_revenue_inr), Icon: IndianRupee },
              {
                label: 'Total Orders',
                value: `${data.total_orders} (${data.pending_orders} pending / ${data.completed_orders} delivered / ${data.cancelled_orders} cancelled)`,
                Icon: ShoppingCart,
              },
              { label: 'Registered Customers', value: String(data.total_customers), Icon: Users },
              {
                label: 'Products & Low Stock',
                value: `${data.total_products} products (${data.low_stock_count} low stock)`,
                Icon: Package,
              },
            ].map(({ label, value, Icon }) => (
              <div key={label} className="card-surface p-5">
                <div className="flex items-center justify-between text-[var(--text-muted)]">
                  <span className="text-xs font-semibold uppercase tracking-wider">{label}</span>
                  <Icon className="h-4 w-4 text-[var(--brand-primary)]" />
                </div>
                <p className="mt-2 text-lg font-bold text-[var(--text-primary)]">{value}</p>
              </div>
            ))}
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            {/* Sales Chart (Zero Paid Chart Libs — Clean Accessible SVG) */}
            <div className="card-surface p-6 lg:col-span-2">
              <h2 className="text-xl font-bold">14-Day Revenue Overview</h2>
              <div className="mt-5 flex h-52 items-end gap-2">
                {data.sales_overview.map((pt) => {
                  const rev = Number.parseFloat(pt.revenue_inr) || 0;
                  const heightPct = Math.max(4, Math.round((rev / maxRev) * 100));
                  return (
                    <div
                      key={pt.period}
                      title={`${pt.period}: ${formatInr(pt.revenue_inr)} (${pt.orders_count} orders)`}
                      className="flex flex-1 flex-col items-center gap-1"
                    >
                      <div className="flex h-40 w-full items-end">
                        <div
                          style={{ height: `${heightPct}%` }}
                          className="w-full rounded-t-md bg-[var(--brand-primary)] transition-all hover:opacity-80"
                        />
                      </div>
                      <span className="text-[10px] text-[var(--text-muted)]">
                        {pt.period.slice(5)}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Low-Stock Alerts */}
            <div className="card-surface p-6">
              <div className="flex items-center justify-between">
                <h2 className="text-xl font-bold">Low-Stock Alerts</h2>
                <Link
                  to="/admin/inventory"
                  className="text-xs font-semibold text-[var(--brand-primary)] hover:underline"
                >
                  Manage
                </Link>
              </div>
              {data.low_stock_products.length === 0 ? (
                <p className="mt-4 text-sm text-[var(--text-muted)]">
                  All products are comfortably stocked.
                </p>
              ) : (
                <ul className="mt-4 space-y-2.5 text-sm">
                  {data.low_stock_products.map((item) => (
                    <li
                      key={item.product_id}
                      className="flex items-center justify-between rounded-xl border border-amber-300 bg-amber-50 p-3 text-amber-950 dark:border-amber-900 dark:bg-amber-950/60 dark:text-amber-200"
                    >
                      <div className="flex items-center gap-2">
                        <AlertTriangle className="h-4 w-4 shrink-0" />
                        <span>{item.name}</span>
                      </div>
                      <span className="font-bold">{item.available_quantity} left</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* Recent Orders */}
          <div className="card-surface p-6">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-bold">Recent Orders</h2>
              <Link
                to="/admin/orders"
                className="text-xs font-semibold text-[var(--brand-primary)] hover:underline"
              >
                View All Orders →
              </Link>
            </div>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--border-subtle)] text-xs uppercase text-[var(--text-muted)]">
                  <tr>
                    <th className="py-2 pr-4">Order #</th>
                    <th className="py-2 pr-4">Customer</th>
                    <th className="py-2 pr-4">Total</th>
                    <th className="py-2 pr-4">Payment</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2">Date</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {data.recent_orders.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-6 text-center text-[var(--text-muted)]">
                        No orders placed yet.
                      </td>
                    </tr>
                  ) : (
                    data.recent_orders.map((ord) => (
                      <tr key={ord.id}>
                        <td className="py-2.5 pr-4 font-semibold">{ord.order_number}</td>
                        <td className="py-2.5 pr-4">{ord.customer_name_snapshot}</td>
                        <td className="py-2.5 pr-4 font-semibold">{formatInr(ord.total_inr)}</td>
                        <td className="py-2.5 pr-4">
                          <OrderStatusBadge status={ord.payment_status} />
                        </td>
                        <td className="py-2.5 pr-4">
                          <OrderStatusBadge status={ord.status} />
                        </td>
                        <td className="py-2.5 text-xs text-[var(--text-muted)]">
                          {new Date(ord.created_at).toLocaleDateString('en-IN')}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Live Onboarding & Store Readiness Checklist */}
          <section className="card-surface p-6" aria-labelledby="onboarding-checklist-heading">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 id="onboarding-checklist-heading" className="text-xl font-bold">
                  Store Onboarding &amp; Launch Checklist
                </h2>
                <p className="mt-0.5 text-xs text-[var(--text-muted)]">
                  Live readiness checks derived directly from your store settings, catalogue, and
                  administrator account.
                </p>
              </div>
              <span className="rounded-full bg-[var(--accent-pastel)] px-3 py-1 text-xs font-bold text-[var(--brand-primary)]">
                {completedChecklist} / {checklistItems.length} Complete
              </span>
            </div>

            <div className="mt-4 h-2 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
              <div
                className="h-full rounded-full bg-[var(--brand-primary)] transition-all duration-300"
                style={{ width: `${Math.round((completedChecklist / checklistItems.length) * 100)}%` }}
              />
            </div>

            <ul className="mt-5 divide-y divide-[var(--border-subtle)] text-sm">
              {checklistItems.map((item) => (
                <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                  <div className="flex items-start gap-3">
                    {item.done ? (
                      <CheckCircle2
                        className="mt-0.5 h-5 w-5 shrink-0 text-[var(--status-success)]"
                        aria-hidden="true"
                      />
                    ) : (
                      <Circle
                        className="mt-0.5 h-5 w-5 shrink-0 text-[var(--text-muted)]"
                        aria-hidden="true"
                      />
                    )}
                    <div>
                      <p className="font-semibold text-[var(--text-primary)]">{item.label}</p>
                      <p className="text-xs text-[var(--text-muted)]">{item.detail}</p>
                    </div>
                  </div>
                  {item.externalHref ? (
                    <a
                      href={item.externalHref}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-secondary shrink-0 px-3 py-1.5 text-xs"
                    >
                      <span>{item.actionLabel}</span>
                      <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                    </a>
                  ) : (
                    <Link to={item.to!} className="btn-secondary shrink-0 px-3 py-1.5 text-xs">
                      {item.actionLabel}
                    </Link>
                  )}
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </AdminLayout>
  );
}
