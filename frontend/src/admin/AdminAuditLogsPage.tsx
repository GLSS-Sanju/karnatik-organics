import { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Search, ShieldCheck } from 'lucide-react';
import { apiFetch } from '../api/client';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import type { AuditLogEntry } from '../types';
import { AdminLayout } from './AdminLayout';

export function AdminAuditLogsPage() {
  const { hasPermission } = useAdminAuth();
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [filterTerm, setFilterTerm] = useState('');

  const canRead = hasPermission('audit.read');

  const fetchLogs = useCallback(async () => {
    if (!canRead) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError('');
    try {
      const rows = await apiFetch<AuditLogEntry[]>('/api/v1/admin/audit-logs?limit=250');
      setLogs(rows);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load audit logs.');
    } finally {
      setLoading(false);
    }
  }, [canRead]);

  useEffect(() => {
    void fetchLogs();
  }, [fetchLogs]);

  const filtered = logs.filter((entry) => {
    if (!filterTerm.trim()) return true;
    const q = filterTerm.trim().toLowerCase();
    return (
      entry.action.toLowerCase().includes(q) ||
      (entry.actor_role || '').toLowerCase().includes(q) ||
      entry.resource_type.toLowerCase().includes(q) ||
      (entry.resource_id || '').toLowerCase().includes(q) ||
      (entry.ip_address || '').toLowerCase().includes(q)
    );
  });

  return (
    <AdminLayout>
      <SEOHead
        title="Admin — Audit Logs"
        description="Immutable security and operations audit logs for Karnatik Organics."
        canonicalPath="/admin/audit-logs"
        noIndex
      />

      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[var(--brand-primary)]">
            <ShieldCheck className="h-4 w-4 text-[#C6A65B]" />
            <span>Security &amp; Compliance</span>
          </div>
          <h1 className="mt-1 text-3xl font-bold">Audit Logs</h1>
        </div>

        <button
          type="button"
          onClick={() => void fetchLogs()}
          disabled={loading}
          className="btn-secondary px-4 py-2 text-xs"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {!canRead ? (
        <div className="card-surface mt-6 p-6 text-sm text-[var(--text-muted)]">
          Your role does not include <code>audit.read</code> permissions.
        </div>
      ) : (
        <div className="card-surface mt-6 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="relative w-full max-w-sm">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
              <input
                type="search"
                aria-label="Filter audit logs"
                value={filterTerm}
                onChange={(e) => setFilterTerm(e.target.value)}
                placeholder="Filter by action, role, resource, or IP..."
                className="input-field py-2 pl-9 text-xs"
              />
            </div>
            <p className="text-xs text-[var(--text-muted)]">
              Showing {filtered.length} of {logs.length} recent event(s)
            </p>
          </div>

          {error && (
            <div className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-900 dark:bg-red-950 dark:text-red-200">
              {error}
            </div>
          )}

          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] uppercase text-[var(--text-muted)]">
                <tr>
                  <th className="py-2.5 pr-4">Timestamp</th>
                  <th className="py-2.5 pr-4">Action</th>
                  <th className="py-2.5 pr-4">Actor Role</th>
                  <th className="py-2.5 pr-4">Resource</th>
                  <th className="py-2.5 pr-4">Details</th>
                  <th className="py-2.5">IP Address</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {loading ? (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-[var(--text-muted)]">
                      Loading audit logs...
                    </td>
                  </tr>
                ) : filtered.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-[var(--text-muted)]">
                      No matching audit log events recorded.
                    </td>
                  </tr>
                ) : (
                  filtered.map((log) => (
                    <tr key={log.id} className="hover:bg-[var(--bg-subtle)]/35">
                      <td className="whitespace-nowrap py-2.5 pr-4 text-[var(--text-muted)]">
                        {new Date(log.created_at).toLocaleString('en-IN')}
                      </td>
                      <td className="py-2.5 pr-4 font-semibold text-[var(--brand-primary)]">
                        {log.action}
                      </td>
                      <td className="py-2.5 pr-4">{log.actor_role || 'system'}</td>
                      <td className="py-2.5 pr-4">
                        {log.resource_type}
                        {log.resource_id ? ` (${log.resource_id.slice(0, 8)})` : ''}
                      </td>
                      <td className="max-w-xs truncate py-2.5 pr-4 text-[var(--text-muted)]">
                        {log.details ? JSON.stringify(log.details) : '—'}
                      </td>
                      <td className="py-2.5 font-mono text-[var(--text-muted)]">
                        {log.ip_address || '—'}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </AdminLayout>
  );
}
