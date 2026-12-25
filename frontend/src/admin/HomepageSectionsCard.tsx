import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Film, Image, Megaphone, RefreshCw } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useToast } from '../context/ToastContext';
import type { HomepageSettings } from '../types';

export function HomepageSectionsCard() {
  const { hasPermission } = useAdminAuth();
  const { showToast } = useToast();
  const [settings, setSettings] = useState<HomepageSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [savingKey, setSavingKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const canManage = hasPermission('homepage.manage');

  const load = useCallback(async () => {
    if (!canManage) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<HomepageSettings>('/api/v1/admin/homepage-settings');
      setSettings(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load homepage section settings.');
    } finally {
      setLoading(false);
    }
  }, [canManage]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!canManage) return null;

  const toggle = async (
    key: 'home_banners_enabled' | 'home_ticker_enabled' | 'home_videos_enabled',
    nextVal: boolean,
  ) => {
    if (!settings) return;
    setSavingKey(key);
    try {
      const updated = await apiFetch<HomepageSettings>('/api/v1/admin/homepage-settings', {
        method: 'PATCH',
        body: JSON.stringify({ [key]: nextVal }),
      });
      setSettings(updated);
      showToast('Homepage section visibility updated.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update switch.', 'error');
    } finally {
      setSavingKey(null);
    }
  };

  const rows: Array<{
    key: 'home_banners_enabled' | 'home_ticker_enabled' | 'home_videos_enabled';
    title: string;
    desc: string;
    to: string;
    Icon: typeof Image;
  }> = [
    {
      key: 'home_banners_enabled',
      title: 'Banner Slider',
      desc: 'Full-width scheduled hero carousel below the header. Switching off hides it without deleting banners.',
      to: '/admin/banners',
      Icon: Image,
    },
    {
      key: 'home_ticker_enabled',
      title: 'Scrolling Strip',
      desc: 'Continuous announcement, product, offer, and click-to-copy coupon marquee.',
      to: '/admin/ticker',
      Icon: Megaphone,
    },
    {
      key: 'home_videos_enabled',
      title: 'Video Row',
      desc: 'Auto-playing muted video cards with click-to-open sound modal.',
      to: '/admin/videos',
      Icon: Film,
    },
  ];

  return (
    <section className="card-surface p-6" aria-labelledby="homepage-sections-heading">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id="homepage-sections-heading" className="text-xl font-bold">
            Homepage Sections
          </h2>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Toggle storefront sections on or off immediately without deleting any uploaded data.
          </p>
        </div>
        {error && (
          <button
            type="button"
            onClick={() => void load()}
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Retry
          </button>
        )}
      </div>

      {loading ? (
        <div className="mt-4 h-24 animate-pulse rounded-xl bg-[var(--bg-subtle)]" />
      ) : error ? (
        <p className="mt-4 rounded-xl border border-red-200 bg-red-50/70 p-3 text-xs text-[var(--status-danger)] dark:border-red-900/50 dark:bg-red-950/30">
          {error}
        </p>
      ) : (
        settings && (
          <div className="mt-4 divide-y divide-[var(--border-subtle)]">
            {rows.map(({ key, title, desc, to, Icon }) => {
              const checked = Boolean(settings[key]);
              return (
                <div
                  key={key}
                  className="flex flex-wrap items-center justify-between gap-4 py-3 first:pt-0 last:pb-0"
                >
                  <div className="flex min-w-0 flex-1 items-start gap-3">
                    <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[var(--accent-pastel)] text-[var(--brand-primary)]">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-sm font-bold text-[var(--text-primary)]">{title}</p>
                        <Link
                          to={to}
                          className="text-[11px] font-semibold text-[var(--brand-primary)] hover:underline"
                        >
                          Manage →
                        </Link>
                      </div>
                      <p className="mt-0.5 text-xs text-[var(--text-muted)]">{desc}</p>
                    </div>
                  </div>
                  <label className="inline-flex shrink-0 cursor-pointer items-center gap-2 text-xs font-semibold">
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={savingKey === key}
                      onChange={(e) => void toggle(key, e.target.checked)}
                      className="h-4 w-4 accent-[var(--brand-primary)]"
                    />
                    <span>{checked ? 'Visible' : 'Hidden'}</span>
                  </label>
                </div>
              );
            })}
          </div>
        )
      )}
    </section>
  );
}
