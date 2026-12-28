import React, { useEffect, useState } from 'react';
import { Database, Download, Trash2 } from 'lucide-react';
import { apiFetch, resolveApiUrl } from '../api/client';
import { useToast } from '../context/ToastContext';

interface BackupSettings {
  backup_enabled: boolean;
  backup_day_of_month: number;
  backup_recipient_email: string;
  backup_retention_count: number;
  backup_last_run_at: string | null;
  smtp_configured: boolean;
}

interface BackupRunItem {
  id: string;
  trigger_type: 'manual' | 'scheduled';
  engine: string;
  filename: string;
  file_size_bytes: number;
  sha256_checksum: string;
  status: 'completed' | 'failed';
  email_sent: boolean;
  email_recipient: string | null;
  email_note: string | null;
  error_message: string | null;
  created_at: string;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function DatabaseBackupsCard() {
  const { showToast } = useToast();
  const [settings, setSettings] = useState<BackupSettings | null>(null);
  const [runs, setRuns] = useState<BackupRunItem[]>([]);
  const [saving, setSaving] = useState(false);
  const [running, setRunning] = useState(false);
  const [sendEmailNow, setSendEmailNow] = useState(true);

  const loadAll = async () => {
    try {
      const [cfg, list] = await Promise.all([
        apiFetch<BackupSettings>('/api/v1/admin/backups/settings'),
        apiFetch<BackupRunItem[]>('/api/v1/admin/backups?limit=20'),
      ]);
      setSettings(cfg);
      setRuns(Array.isArray(list) ? list : []);
    } catch {
      setSettings(null);
      setRuns([]);
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    setSaving(true);
    try {
      const updated = await apiFetch<BackupSettings>('/api/v1/admin/backups/settings', {
        method: 'PATCH',
        body: JSON.stringify({
          backup_enabled: settings.backup_enabled,
          backup_day_of_month: Number(settings.backup_day_of_month),
          backup_recipient_email: settings.backup_recipient_email.trim(),
          backup_retention_count: Number(settings.backup_retention_count),
        }),
      });
      setSettings(updated);
      showToast('Monthly database backup settings saved.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save backup settings.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleRunNow = async () => {
    setRunning(true);
    try {
      const run = await apiFetch<BackupRunItem>('/api/v1/admin/backups/run', {
        method: 'POST',
        body: JSON.stringify({
          send_email: sendEmailNow && Boolean(settings?.backup_recipient_email.trim()),
        }),
      });
      if (run.status === 'completed') {
        showToast(
          run.email_sent
            ? `Backup created (${formatBytes(run.file_size_bytes)}) and emailed.`
            : `Backup created (${formatBytes(run.file_size_bytes)}).`,
          'success'
        );
      } else {
        showToast(run.error_message || 'Backup failed.', 'error');
      }
      await loadAll();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Backup request failed.', 'error');
    } finally {
      setRunning(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await apiFetch(`/api/v1/admin/backups/${id}`, { method: 'DELETE' });
      showToast('Backup archive deleted.', 'info');
      await loadAll();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to delete backup.', 'error');
    }
  };

  if (!settings) {
    return null;
  }

  return (
    <div className="card-surface p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-bold">
            <Database className="h-5 w-5 text-[#9C2220]" />
            Database Backups (Super Admin Only)
          </h2>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Compressed database archives are stored outside public web paths (`storage/backups`).
            Restoring encrypted customer records requires the matching server `SECRET_KEY`.
          </p>
        </div>
        <span
          className={`rounded-full px-3 py-1 text-xs font-semibold ${settings.smtp_configured
              ? 'bg-[#9C2220]/10 text-[#9C2220]'
              : 'bg-amber-500/10 text-amber-700 dark:text-amber-300'
            }`}
        >
          {settings.smtp_configured ? 'SMTP Email Ready' : 'SMTP Not Configured'}
        </span>
      </div>

      <form onSubmit={handleSave} className="mt-5 grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <label className="flex items-center gap-2 text-sm font-medium md:col-span-2 lg:col-span-4">
          <input
            type="checkbox"
            checked={settings.backup_enabled}
            onChange={(e) => setSettings({ ...settings, backup_enabled: e.target.checked })}
            className="h-4 w-4 accent-[#9C2220]"
          />
          Enable Automatic Monthly Backup (invoked via server cron / systemd timer)
        </label>

        <div>
          <label className="block text-xs font-semibold uppercase text-[var(--text-muted)]">
            Day of Month (1–28)
          </label>
          <input
            type="number"
            min={1}
            max={28}
            value={settings.backup_day_of_month}
            onChange={(e) =>
              setSettings({ ...settings, backup_day_of_month: Number(e.target.value) || 1 })
            }
            className="input-field mt-1 w-full text-base"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold uppercase text-[var(--text-muted)]">
            Keep Latest Archives (1–36)
          </label>
          <input
            type="number"
            min={1}
            max={36}
            value={settings.backup_retention_count}
            onChange={(e) =>
              setSettings({ ...settings, backup_retention_count: Number(e.target.value) || 6 })
            }
            className="input-field mt-1 w-full text-base"
          />
        </div>

        <div className="md:col-span-2">
          <label className="block text-xs font-semibold uppercase text-[var(--text-muted)]">
            Backup Notification / Attachment Email
          </label>
          <input
            type="email"
            placeholder="owner@karnatikorganics.com"
            value={settings.backup_recipient_email}
            onChange={(e) =>
              setSettings({ ...settings, backup_recipient_email: e.target.value })
            }
            className="input-field mt-1 w-full text-base"
          />
        </div>

        <div className="flex flex-wrap items-center gap-3 md:col-span-2 lg:col-span-4">
          <button type="submit" disabled={saving} className="btn-primary px-5 py-2 text-sm">
            {saving ? 'Saving...' : 'Save Backup Settings'}
          </button>

          <button
            type="button"
            onClick={handleRunNow}
            disabled={running}
            className="btn-outline px-5 py-2 text-sm"
          >
            {running ? 'Creating Backup...' : 'Run Backup Now'}
          </button>

          <label className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
            <input
              type="checkbox"
              checked={sendEmailNow}
              onChange={(e) => setSendEmailNow(e.target.checked)}
              className="h-3.5 w-3.5 accent-[#9C2220]"
            />
            Send copy by email (attaches up to 18 MB)
          </label>

          {settings.backup_last_run_at && (
            <span className="ml-auto text-xs text-[var(--text-muted)]">
              Last completed: {new Date(settings.backup_last_run_at).toLocaleString('en-IN')}
            </span>
          )}
        </div>
      </form>

      <div className="mt-6 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[var(--border-subtle)] uppercase text-[var(--text-muted)]">
            <tr>
              <th className="py-2 pr-4">Date</th>
              <th className="py-2 pr-4">Trigger</th>
              <th className="py-2 pr-4">Engine</th>
              <th className="py-2 pr-4">Size</th>
              <th className="py-2 pr-4">Checksum</th>
              <th className="py-2 pr-4">Email</th>
              <th className="py-2 pr-4">Status</th>
              <th className="py-2 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-subtle)]">
            {runs.length === 0 ? (
              <tr>
                <td colSpan={8} className="py-4 text-center text-[var(--text-muted)]">
                  No backups generated yet.
                </td>
              </tr>
            ) : (
              runs.map((run) => (
                <tr key={run.id}>
                  <td className="py-2 pr-4 whitespace-nowrap text-[var(--text-muted)]">
                    {new Date(run.created_at).toLocaleString('en-IN')}
                  </td>
                  <td className="py-2 pr-4 capitalize">{run.trigger_type}</td>
                  <td className="py-2 pr-4 uppercase">{run.engine}</td>
                  <td className="py-2 pr-4 whitespace-nowrap">{formatBytes(run.file_size_bytes)}</td>
                  <td className="py-2 pr-4 font-mono text-[11px] text-[var(--text-muted)]">
                    {run.sha256_checksum ? `${run.sha256_checksum.slice(0, 12)}…` : '—'}
                  </td>
                  <td className="py-2 pr-4">
                    {run.email_sent
                      ? run.email_note === 'summary_only_large_file'
                        ? 'Summary sent'
                        : 'Attached'
                      : run.email_note || '—'}
                  </td>
                  <td className="py-2 pr-4">
                    <span
                      className={`rounded-full px-2 py-0.5 font-semibold ${run.status === 'completed'
                          ? 'bg-[#9C2220]/10 text-[#9C2220]'
                          : 'bg-red-500/15 text-red-700 dark:text-red-300'
                        }`}
                    >
                      {run.status}
                    </span>
                  </td>
                  <td className="py-2 text-right whitespace-nowrap">
                    {run.status === 'completed' && (
                      <a
                        href={resolveApiUrl(`/api/v1/admin/backups/${run.id}/download`)}
                        className="mr-3 inline-flex items-center gap-1 font-semibold text-[#9C2220] hover:underline"
                      >
                        <Download className="h-3.5 w-3.5" />
                        Download
                      </a>
                    )}
                    <button
                      type="button"
                      onClick={() => void handleDelete(run.id)}
                      className="inline-flex items-center gap-1 text-[var(--text-muted)] hover:text-red-600"
                      aria-label={`Delete backup ${run.filename}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Delete
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
