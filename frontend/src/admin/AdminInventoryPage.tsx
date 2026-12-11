import React, { useEffect, useState } from 'react';
import { Sliders } from 'lucide-react';
import { apiFetch } from '../api/client';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useToast } from '../context/ToastContext';
import type { InventoryItem, InventoryTransaction } from '../types';
import { AdminLayout } from './AdminLayout';

export function AdminInventoryPage() {
  const { hasPermission } = useAdminAuth();
  const { showToast } = useToast();

  const [items, setItems] = useState<InventoryItem[]>([]);
  const [transactions, setTransactions] = useState<InventoryTransaction[]>([]);
  const [filter, setFilter] = useState<string>('');
  const [adjustTarget, setAdjustTarget] = useState<InventoryItem | null>(null);
  const [delta, setDelta] = useState('10');
  const [reason, setReason] = useState('restock');
  const [note, setNote] = useState('');
  const [threshold, setThreshold] = useState('5');
  const [busy, setBusy] = useState(false);

  const loadData = async () => {
    const qs = filter ? `?filter_status=${filter}` : '';
    const [invRows, txRows] = await Promise.all([
      apiFetch<InventoryItem[]>(`/api/v1/admin/inventory${qs}`),
      apiFetch<InventoryTransaction[]>('/api/v1/admin/inventory/transactions?limit=50'),
    ]);
    setItems(invRows);
    setTransactions(txRows);
  };

  useEffect(() => {
    void loadData();
  }, [filter]);

  const handleAdjust = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!adjustTarget) return;
    setBusy(true);
    try {
      await apiFetch(`/api/v1/admin/inventory/${adjustTarget.product_id}/adjust`, {
        method: 'POST',
        body: JSON.stringify({
          quantity_delta: Number(delta),
          reason,
          note: note.trim() || null,
          low_stock_threshold: Number(threshold),
        }),
      });
      setAdjustTarget(null);
      setNote('');
      showToast('Inventory updated.', 'success');
      await loadData();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Stock adjustment failed.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const canAdjust = hasPermission('inventory.adjust');

  return (
    <AdminLayout>
      <SEOHead
        title="Admin — Inventory"
        description="Monitor stock alerts, adjust quantities, and audit inventory history."
        canonicalPath="/admin/inventory"
        noIndex
      />

      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-bold">Inventory Management</h1>
        <div className="flex gap-2">
          {[
            { val: '', label: 'All' },
            { val: 'low_stock', label: 'Low Stock' },
            { val: 'out_of_stock', label: 'Out of Stock' },
          ].map((btn) => (
            <button
              key={btn.label}
              type="button"
              onClick={() => setFilter(btn.val)}
              className={filter === btn.val ? 'btn-primary px-3 py-1.5 text-xs' : 'btn-secondary px-3 py-1.5 text-xs'}
            >
              {btn.label}
            </button>
          ))}
        </div>
      </div>

      <div className="card-surface mt-6 overflow-x-auto p-4">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-[var(--border-subtle)] text-xs uppercase text-[var(--text-muted)]">
            <tr>
              <th className="py-2 pr-4">Product</th>
              <th className="py-2 pr-4">SKU</th>
              <th className="py-2 pr-4">Available Qty</th>
              <th className="py-2 pr-4">Alert Threshold</th>
              <th className="py-2 pr-4">Stock Status</th>
              <th className="py-2 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-subtle)]">
            {items.map((item) => (
              <tr key={item.product_id}>
                <td className="py-3 pr-4 font-semibold">{item.product_name}</td>
                <td className="py-3 pr-4 text-xs">{item.sku}</td>
                <td className="py-3 pr-4 font-bold">{item.available_quantity}</td>
                <td className="py-3 pr-4">{item.low_stock_threshold}</td>
                <td className="py-3 pr-4">
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      item.stock_status === 'out_of_stock'
                        ? 'bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200'
                        : item.stock_status === 'low_stock'
                        ? 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200'
                        : 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200'
                    }`}
                  >
                    {item.stock_status.replace(/_/g, ' ')}
                  </span>
                </td>
                <td className="py-3 text-right">
                  {canAdjust && (
                    <button
                      type="button"
                      onClick={() => {
                        setAdjustTarget(item);
                        setThreshold(String(item.low_stock_threshold));
                      }}
                      className="btn-secondary px-2.5 py-1 text-xs"
                    >
                      <Sliders className="h-3.5 w-3.5" />
                      Adjust
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Transaction History */}
      <div className="card-surface mt-8 p-6">
        <h2 className="text-xl font-bold">Inventory Ledger History</h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--border-subtle)] uppercase text-[var(--text-muted)]">
              <tr>
                <th className="py-2 pr-4">Time</th>
                <th className="py-2 pr-4">Product</th>
                <th className="py-2 pr-4">Change</th>
                <th className="py-2 pr-4">After</th>
                <th className="py-2 pr-4">Reason</th>
                <th className="py-2">Note</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {transactions.map((tx) => (
                <tr key={tx.id}>
                  <td className="py-2 pr-4 text-[var(--text-muted)]">
                    {new Date(tx.created_at).toLocaleString('en-IN')}
                  </td>
                  <td className="py-2 pr-4 font-semibold">{tx.product_name}</td>
                  <td
                    className={`py-2 pr-4 font-bold ${
                      tx.quantity_delta >= 0 ? 'text-emerald-600' : 'text-red-600'
                    }`}
                  >
                    {tx.quantity_delta >= 0 ? `+${tx.quantity_delta}` : tx.quantity_delta}
                  </td>
                  <td className="py-2 pr-4">{tx.quantity_after}</td>
                  <td className="py-2 pr-4">{tx.reason}</td>
                  <td className="py-2 text-[var(--text-muted)]">{tx.note || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {adjustTarget && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
        >
          <div className="card-surface w-full max-w-md p-6">
            <h2 className="text-xl font-bold">Adjust Stock — {adjustTarget.product_name}</h2>
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              Current Stock: {adjustTarget.available_quantity}
            </p>
            <form onSubmit={handleAdjust} className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-semibold">
                  Quantity Change (positive to add, negative to deduct)
                </label>
                <input
                  type="number"
                  required
                  value={delta}
                  onChange={(e) => setDelta(e.target.value)}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Reason</label>
                <select
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  className="input-field mt-1"
                >
                  <option value="restock">New Batch Restock</option>
                  <option value="manual_adjustment">Manual Count Adjustment</option>
                  <option value="damage_writeoff">Damaged / Write-Off</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold">Low Stock Alert Threshold</label>
                <input
                  type="number"
                  min="0"
                  value={threshold}
                  onChange={(e) => setThreshold(e.target.value)}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Note</label>
                <input
                  type="text"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Batch # or audit note"
                  className="input-field mt-1"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setAdjustTarget(null)}
                  className="btn-secondary"
                >
                  Cancel
                </button>
                <button type="submit" disabled={busy} className="btn-primary">
                  Apply Adjustment
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AdminLayout>
  );
}
