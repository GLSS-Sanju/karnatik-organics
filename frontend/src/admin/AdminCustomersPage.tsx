import { useEffect, useState } from 'react';
import { Eye, Search, ShieldAlert, UserCheck, UserX } from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { ConfirmModal } from '../components/ConfirmModal';
import { OrderStatusBadge } from '../components/OrderStatusBadge';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useToast } from '../context/ToastContext';
import type { AdminCustomerDetail, AdminCustomerSummary } from '../types';
import { AdminLayout } from './AdminLayout';

export function AdminCustomersPage() {
  const { hasPermission } = useAdminAuth();
  const { showToast } = useToast();
  const [customers, setCustomers] = useState<AdminCustomerSummary[]>([]);
  const [search, setSearch] = useState('');
  const [segment, setSegment] = useState<'all' | 'repeat' | 'vip' | 'first_time' | 'quiet'>('all');
  const [selected, setSelected] = useState<AdminCustomerDetail | null>(null);
  const [confirmTarget, setConfirmTarget] = useState<AdminCustomerSummary | null>(null);
  const [busy, setBusy] = useState(false);

  const loadCustomers = async (q = search) => {
    const qs = q.trim() ? `?search=${encodeURIComponent(q.trim())}` : '';
    const rows = await apiFetch<AdminCustomerSummary[]>(`/api/v1/admin/customers${qs}`);
    setCustomers(rows);
  };

  useEffect(() => {
    void loadCustomers('');
  }, []);

  const viewCustomer = async (id: string) => {
    const detail = await apiFetch<AdminCustomerDetail>(`/api/v1/admin/customers/${id}`);
    setSelected(detail);
  };

  const toggleStatus = async () => {
    if (!confirmTarget) return;
    setBusy(true);
    try {
      await apiFetch(`/api/v1/admin/customers/${confirmTarget.id}/status`, {
        method: 'PATCH',
        body: JSON.stringify({
          is_active: !confirmTarget.is_active,
          reason: confirmTarget.is_active ? 'Suspended by admin' : 'Reactivated by admin',
        }),
      });
      setConfirmTarget(null);
      showToast('Customer account status updated.', 'success');
      await loadCustomers();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update status.', 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <AdminLayout>
      <SEOHead
        title="Admin — Customers"
        description="Manage customer accounts and view order histories."
        canonicalPath="/admin/customers"
        noIndex
      />

      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold">Customer Management</h1>
          <p className="mt-1 flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
            <ShieldAlert className="h-4 w-4 text-[var(--brand-primary)]" />
            Cryptographic Privacy Enforced: Passwords use Argon2id hashes, login emails &amp;
            tokens use HMAC-SHA256/SHA-256 digests, and PII is AES-128+HMAC encrypted at rest.
          </p>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void loadCustomers();
          }}
          className="flex gap-2"
        >
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name, email, mobile..."
              className="input-field pl-9 text-sm"
            />
          </div>
          <button type="submit" className="btn-primary px-4">
            Search
          </button>
        </form>
      </div>

      <div className="mt-5 flex flex-wrap gap-2">
        {(
          [
            ['all', `All (${customers.length})`],
            ['repeat', `Repeat Buyers (${customers.filter((c) => c.total_orders >= 2).length})`],
            ['vip', `Big Spenders ₹1,000+ (${customers.filter((c) => Number(c.total_spent_inr) >= 1000).length})`],
            ['first_time', `First-Time (${customers.filter((c) => c.total_orders === 1).length})`],
            ['quiet', `No Orders Yet (${customers.filter((c) => c.total_orders === 0).length})`],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setSegment(key)}
            className={`rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${
              segment === key
                ? 'border-[var(--brand-primary)] bg-[var(--brand-primary)] text-white dark:text-slate-950'
                : 'border-[var(--border-subtle)] hover:bg-[var(--bg-subtle)]'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="card-surface mt-4 overflow-x-auto p-4">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-[var(--border-subtle)] text-xs uppercase text-[var(--text-muted)]">
            <tr>
              <th className="py-2 pr-4">Customer</th>
              <th className="py-2 pr-4">Email</th>
              <th className="py-2 pr-4">Mobile</th>
              <th className="py-2 pr-4">Joined</th>
              <th className="py-2 pr-4">Orders</th>
              <th className="py-2 pr-4">Status</th>
              <th className="py-2 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-subtle)]">
            {customers.filter((c) => {
              if (segment === 'repeat') return c.total_orders >= 2;
              if (segment === 'vip') return Number(c.total_spent_inr) >= 1000;
              if (segment === 'first_time') return c.total_orders === 1;
              if (segment === 'quiet') return c.total_orders === 0;
              return true;
            }).length === 0 ? (
              <tr>
                <td colSpan={7} className="py-8 text-center text-[var(--text-muted)]">
                  No matching customers found.
                </td>
              </tr>
            ) : (
              customers
                .filter((c) => {
                  if (segment === 'repeat') return c.total_orders >= 2;
                  if (segment === 'vip') return Number(c.total_spent_inr) >= 1000;
                  if (segment === 'first_time') return c.total_orders === 1;
                  if (segment === 'quiet') return c.total_orders === 0;
                  return true;
                })
                .map((c) => (
                <tr key={c.id}>
                  <td className="py-3 pr-4 font-semibold">{c.full_name}</td>
                  <td className="py-3 pr-4">{c.email}</td>
                  <td className="py-3 pr-4">{c.mobile_number}</td>
                  <td className="py-3 pr-4 text-xs text-[var(--text-muted)]">
                    {new Date(c.created_at).toLocaleDateString('en-IN')}
                  </td>
                  <td className="py-3 pr-4">
                    {c.total_orders} ({formatInr(c.total_spent_inr)})
                  </td>
                  <td className="py-3 pr-4">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        c.is_active
                          ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200'
                          : 'bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200'
                      }`}
                    >
                      {c.is_active ? 'Active' : 'Suspended'}
                    </span>
                  </td>
                  <td className="py-3 text-right">
                    <div className="inline-flex gap-2">
                      <button
                        type="button"
                        onClick={() => void viewCustomer(c.id)}
                        className="btn-secondary px-2.5 py-1 text-xs"
                      >
                        <Eye className="h-3.5 w-3.5" />
                        History
                      </button>
                      {hasPermission('customers.manage') && (
                        <button
                          type="button"
                          onClick={() => setConfirmTarget(c)}
                          className="btn-secondary px-2.5 py-1 text-xs"
                        >
                          {c.is_active ? (
                            <>
                              <UserX className="h-3.5 w-3.5 text-[var(--status-danger)]" />
                              Suspend
                            </>
                          ) : (
                            <>
                              <UserCheck className="h-3.5 w-3.5 text-[var(--status-success)]" />
                              Activate
                            </>
                          )}
                        </button>
                      )}
                    </div>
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
          <div className="card-surface max-h-[85vh] w-full max-w-2xl overflow-y-auto p-6">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-2xl font-bold">{selected.full_name}</h2>
                <p className="text-xs text-[var(--text-muted)]">
                  ID: {selected.id} • {selected.email} • {selected.mobile_number}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="btn-secondary px-3 py-1 text-xs"
              >
                Close
              </button>
            </div>
            <h3 className="mt-5 font-bold">Order History ({selected.orders.length})</h3>
            <div className="mt-3 space-y-2 text-sm">
              {selected.orders.length === 0 ? (
                <p className="text-[var(--text-muted)]">No orders yet.</p>
              ) : (
                selected.orders.map((ord) => (
                  <div
                    key={ord.id}
                    className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] p-3"
                  >
                    <div>
                      <span className="font-semibold">{ord.order_number}</span>
                      <p className="text-xs text-[var(--text-muted)]">
                        {new Date(ord.created_at).toLocaleString('en-IN')}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <OrderStatusBadge status={ord.status} />
                      <span className="font-bold">{formatInr(ord.total_inr)}</span>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      <ConfirmModal
        open={Boolean(confirmTarget)}
        title={confirmTarget?.is_active ? 'Suspend Customer Account?' : 'Reactivate Customer Account?'}
        message={
          confirmTarget?.is_active
            ? `Suspending ${confirmTarget.email} will immediately revoke active sessions and prevent login.`
            : `Reactivating ${confirmTarget?.email} will allow the customer to sign in again.`
        }
        confirmLabel={confirmTarget?.is_active ? 'Suspend Account' : 'Activate Account'}
        danger={Boolean(confirmTarget?.is_active)}
        loading={busy}
        onConfirm={() => void toggleStatus()}
        onCancel={() => setConfirmTarget(null)}
      />
    </AdminLayout>
  );
}
