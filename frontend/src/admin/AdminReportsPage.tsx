import { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { formatOrderStatus } from '../components/OrderStatusBadge';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import type { SalesReport } from '../types';
import { AdminLayout } from './AdminLayout';

export function AdminReportsPage() {
  const { hasPermission } = useAdminAuth();
  const [period, setPeriod] = useState<'daily' | 'weekly' | 'monthly'>('daily');
  const [report, setReport] = useState<SalesReport | null>(null);

  useEffect(() => {
    apiFetch<SalesReport>(`/api/v1/admin/reports/sales?period=${period}`)
      .then(setReport)
      .catch(() => setReport(null));
  }, [period]);

  return (
    <AdminLayout>
      <SEOHead
        title="Admin — Sales Reports"
        description="Daily, weekly, monthly, and product-wise sales analytics with CSV/Excel export."
        canonicalPath="/admin/reports"
        noIndex
      />

      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-bold">Sales Reports</h1>

        <div className="flex flex-wrap items-center gap-2">
          {(['daily', 'weekly', 'monthly'] as const).map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => setPeriod(p)}
              className={
                period === p
                  ? 'btn-primary px-3 py-1.5 text-xs capitalize'
                  : 'btn-secondary px-3 py-1.5 text-xs capitalize'
              }
            >
              {p}
            </button>
          ))}

          <a
            href={`/api/v1/admin/reports/export?report_type=sales&format=csv&period=${period}`}
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            <Download className="h-3.5 w-3.5" />
            Sales CSV
          </a>
          <a
            href={`/api/v1/admin/reports/export?report_type=sales&format=xlsx&period=${period}`}
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            <Download className="h-3.5 w-3.5" />
            Sales Excel (.xlsx)
          </a>
          {hasPermission('orders.read') && (
            <>
              <a
                href={`/api/v1/admin/reports/export?report_type=orders&format=csv&period=${period}`}
                className="btn-secondary px-3 py-1.5 text-xs"
              >
                <Download className="h-3.5 w-3.5" />
                Orders CSV
              </a>
              <a
                href={`/api/v1/admin/reports/export?report_type=orders&format=xlsx&period=${period}`}
                className="btn-secondary px-3 py-1.5 text-xs"
              >
                <Download className="h-3.5 w-3.5" />
                Orders XLSX
              </a>
            </>
          )}
          {hasPermission('customers.read') && (
            <>
              <a
                href={`/api/v1/admin/reports/export?report_type=customers&format=csv`}
                className="btn-secondary px-3 py-1.5 text-xs"
              >
                <Download className="h-3.5 w-3.5" />
                Customers CSV
              </a>
              <a
                href={`/api/v1/admin/reports/export?report_type=customers&format=xlsx`}
                className="btn-secondary px-3 py-1.5 text-xs"
              >
                <Download className="h-3.5 w-3.5" />
                Customers XLSX
              </a>
            </>
          )}
        </div>
      </div>

      {report && (
        <div className="mt-6 space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="card-surface p-5">
              <p className="text-xs uppercase text-[var(--text-muted)]">Total Revenue</p>
              <p className="mt-1 text-2xl font-bold text-[var(--brand-primary)]">
                {formatInr(report.total_revenue_inr)}
              </p>
            </div>
            <div className="card-surface p-5">
              <p className="text-xs uppercase text-[var(--text-muted)]">Total Orders</p>
              <p className="mt-1 text-2xl font-bold">{report.total_orders}</p>
            </div>
            <div className="card-surface p-5">
              <p className="text-xs uppercase text-[var(--text-muted)]">Best-Selling Soap</p>
              <p className="mt-1 text-xl font-bold">
                {report.best_selling_products[0]?.product_name || 'No sales yet'}
              </p>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="card-surface p-6">
              <h2 className="text-xl font-bold capitalize">{period} Sales Breakdown</h2>
              <table className="mt-4 w-full text-left text-sm">
                <thead className="border-b border-[var(--border-subtle)] text-xs uppercase text-[var(--text-muted)]">
                  <tr>
                    <th className="py-2">Period</th>
                    <th className="py-2">Orders</th>
                    <th className="py-2 text-right">Revenue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {report.time_series.length === 0 ? (
                    <tr>
                      <td colSpan={3} className="py-6 text-center text-[var(--text-muted)]">
                        No completed/active orders recorded yet.
                      </td>
                    </tr>
                  ) : (
                    report.time_series.map((pt) => (
                      <tr key={pt.period}>
                        <td className="py-2 font-medium">{pt.period}</td>
                        <td className="py-2">{pt.orders_count}</td>
                        <td className="py-2 text-right font-semibold">
                          {formatInr(pt.revenue_inr)}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            <div className="card-surface p-6">
              <h2 className="text-xl font-bold">Product-Wise Sales</h2>
              <table className="mt-4 w-full text-left text-sm">
                <thead className="border-b border-[var(--border-subtle)] text-xs uppercase text-[var(--text-muted)]">
                  <tr>
                    <th className="py-2">Product</th>
                    <th className="py-2">Units Sold</th>
                    <th className="py-2 text-right">Revenue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {report.product_sales.length === 0 ? (
                    <tr>
                      <td colSpan={3} className="py-6 text-center text-[var(--text-muted)]">
                        No product sales recorded yet.
                      </td>
                    </tr>
                  ) : (
                    report.product_sales.map((prod) => (
                      <tr key={prod.product_id}>
                        <td className="py-2 font-medium">{prod.product_name}</td>
                        <td className="py-2">{prod.units_sold}</td>
                        <td className="py-2 text-right font-semibold">
                          {formatInr(prod.revenue_inr)}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card-surface p-6">
            <h2 className="text-xl font-bold">Order Status Breakdown</h2>
            <div className="mt-4 flex flex-wrap gap-3">
              {Object.entries(report.status_breakdown).map(([st, cnt]) => (
                <div
                  key={st}
                  className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-4 py-2.5 text-sm"
                >
                  <span className="text-[var(--text-muted)]">{formatOrderStatus(st)}:</span>{' '}
                  <strong>{cnt}</strong>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </AdminLayout>
  );
}
