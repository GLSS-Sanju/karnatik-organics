import React, { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Bell,
  BookOpen,
  Boxes,
  CheckCheck,
  FileText,
  Film,
  Gift,
  Image,
  LayoutDashboard,
  LogOut,
  Megaphone,
  Menu,
  Moon,
  Package,
  Settings,
  ShieldCheck,
  ShoppingCart,
  Sparkles,
  Sun,
  Tag,
  Users,
  X,
} from 'lucide-react';
import { apiFetch } from '../api/client';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useStoreInfo, withBrandingVersion } from '../context/StoreContext';
import { useTheme } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import type { AdminNotification } from '../types';

const ADMIN_NAV = [
  { to: '/admin/dashboard', label: 'Dashboard & Team', perm: '', Icon: LayoutDashboard },
  { to: '/admin/orders', label: 'Orders', perm: 'orders.read', Icon: ShoppingCart },
  { to: '/admin/products', label: 'Products & Reviews', perm: 'products.read', Icon: Package },
  { to: '/admin/content', label: 'Ingredients & Our Story', perm: 'content.manage', Icon: BookOpen },
  { to: '/admin/banners', label: 'Homepage Banners', perm: 'homepage.manage', Icon: Image },
  { to: '/admin/ticker', label: 'Scrolling Ticker', perm: 'homepage.manage', Icon: Megaphone },
  { to: '/admin/videos', label: 'Video Row', perm: 'homepage.manage', Icon: Film },
  { to: '/admin/festivals', label: 'Festival Themes', perm: 'homepage.manage', Icon: Sparkles },
  { to: '/admin/pages', label: 'Page Builder', perm: 'homepage.manage', Icon: FileText },
  { to: '/admin/coupons', label: 'Coupons & Offers', perm: 'coupons.manage', Icon: Tag },
  { to: '/admin/spin-wheel', label: 'Lucky Spin Wheel', perm: 'coupons.manage', Icon: Gift },
  { to: '/admin/inventory', label: 'Inventory', perm: 'inventory.read', Icon: Boxes },
  { to: '/admin/customers', label: 'Customers', perm: 'customers.read', Icon: Users },
  { to: '/admin/reports', label: 'Reports & Exports', perm: 'reports.read', Icon: BarChart3 },
  { to: '/admin/audit-logs', label: 'Audit Logs', perm: 'audit.read', Icon: ShieldCheck },
  { to: '/admin/settings', label: 'Settings, Team & 2FA', perm: 'settings.manage', Icon: Settings },
];

export function AdminLayout({ children }: { children: React.ReactNode }) {
  const { admin, loading, logoutAdmin, hasPermission } = useAdminAuth();
  const { storeInfo } = useStoreInfo();
  const { theme, toggleTheme } = useTheme();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifications, setNotifications] = useState<AdminNotification[]>([]);
  const [notifOpen, setNotifOpen] = useState(false);
  const [desktopPerm, setDesktopPerm] = useState<string>(
    typeof window !== 'undefined' && 'Notification' in window ? window.Notification.permission : 'unsupported',
  );
  const seenNotifIdsRef = useRef<Set<string>>(new Set());
  const firstPollRef = useRef(true);

  useEffect(() => {
    if (!loading && !admin) {
      navigate('/login');
    }
  }, [admin, loading, navigate]);

  const canReadNotifs = Boolean(admin && hasPermission('notifications.read'));

  const loadNotifications = async () => {
    if (!canReadNotifs) return;
    try {
      const res = await apiFetch<AdminNotification[]>('/api/v1/admin/notifications?limit=30');
      const list = Array.isArray(res) ? res : [];
      if (!firstPollRef.current) {
        for (const item of list) {
          if (!item.is_read && !seenNotifIdsRef.current.has(item.id)) {
            showToast(`${item.title}: ${item.message}`, 'info');
            if (desktopPerm === 'granted' && 'Notification' in window) {
              try {
                new window.Notification(item.title, {
                  body: item.message,
                  icon: '/images/brand/logo.png',
                });
              } catch {
                // ignore browser notification failures
              }
            }
          }
        }
      }
      for (const item of list) {
        seenNotifIdsRef.current.add(item.id);
      }
      firstPollRef.current = false;
      setNotifications(list);
    } catch {
      // ignore transient polling failure
    }
  };

  useEffect(() => {
    if (!canReadNotifs) return;
    void loadNotifications();
    const timer = window.setInterval(() => {
      void loadNotifications();
    }, 25000);
    return () => window.clearInterval(timer);
  }, [canReadNotifs, desktopPerm]);

  const enableDesktopAlerts = async () => {
    if (typeof window === 'undefined' || !('Notification' in window)) return;
    try {
      const res = await window.Notification.requestPermission();
      setDesktopPerm(res);
      if (res === 'granted') {
        new window.Notification('Karnatik Organics Alerts Enabled', {
          body: 'You will receive Windows/Browser system notifications for new soap orders & CRM reminders.',
        });
      }
    } catch {
      // ignore
    }
  };

  const markRead = async (id: string) => {
    await apiFetch(`/api/v1/admin/notifications/${id}/read`, { method: 'POST' }).catch(() => null);
    setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
  };

  const markAllRead = async () => {
    await apiFetch('/api/v1/admin/notifications/read-all', { method: 'POST' }).catch(() => null);
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
  };

  if (loading || !admin) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-[var(--text-muted)]">
        Verifying administrator session...
      </div>
    );
  }

  const visibleLinks = ADMIN_NAV.filter((item) => !item.perm || hasPermission(item.perm));
  const currentNav = ADMIN_NAV.find((item) => pathname.startsWith(item.to));
  const accessDenied = Boolean(currentNav && currentNav.perm && !hasPermission(currentNav.perm));

  return (
    <div className="flex min-h-screen bg-[var(--bg-primary)]">
      {/* Sidebar */}
      <aside
        className={`no-print fixed inset-y-0 left-0 z-40 w-64 transform border-r border-[var(--border-subtle)] bg-[var(--bg-surface)] transition-transform lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-5 py-4">
          <Link to="/admin/dashboard" className="flex items-center gap-2.5 font-serif text-lg font-bold">
            {storeInfo.logo_url ? (
              <img
                src={withBrandingVersion(storeInfo.logo_url, storeInfo.branding_version)}
                alt={`${storeInfo.business_name} logo`}
                width={32}
                height={32}
                className="h-8 w-8 shrink-0 rounded-full object-contain ring-1 ring-[var(--border-subtle)]"
              />
            ) : (
              <picture className="h-8 w-8 shrink-0">
                <source srcSet="/images/brand/logo.webp" type="image/webp" />
                <img
                  src="/images/brand/logo.png"
                  alt={`${storeInfo.business_name} logo`}
                  width={32}
                  height={32}
                  className="h-8 w-8 rounded-full object-contain ring-1 ring-[var(--border-subtle)]"
                />
              </picture>
            )}
            <span>Karnatik Admin</span>
          </Link>
          <button
            type="button"
            aria-label="Close sidebar"
            onClick={() => setSidebarOpen(false)}
            className="rounded p-1 lg:hidden"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav aria-label="Administrator navigation" className="space-y-1 p-3">
          {visibleLinks.map(({ to, label, Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-[var(--brand-primary)] text-white dark:text-slate-950'
                    : 'text-[var(--text-muted)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]'
                }`
              }
            >
              <Icon className="h-4 w-4" />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="mt-auto border-t border-[var(--border-subtle)] p-4 text-xs">
          <p className="font-semibold text-[var(--text-primary)]">{admin.display_name}</p>
          <p className="text-[var(--text-muted)]">
            Role:{' '}
            {admin.role === 'super_admin'
              ? 'Super Admin'
              : admin.role === 'store_manager'
                ? 'Admin Manager'
                : admin.role === 'order_staff'
                  ? 'Delivery Person'
                  : admin.role}
          </p>
          <Link to="/" className="mt-2 inline-block text-[var(--brand-primary)] hover:underline">
            View Storefront →
          </Link>
        </div>
      </aside>

      <div className="flex flex-1 flex-col min-w-0">
        <header className="no-print flex items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-3 sm:px-6">
          <button
            type="button"
            aria-label="Open menu"
            onClick={() => setSidebarOpen(true)}
            className="rounded-lg border border-[var(--border-subtle)] p-2 lg:hidden"
          >
            <Menu className="h-4 w-4" />
          </button>
          <span className="hidden text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] sm:inline">
            Operations &amp; Security Console
          </span>

          <div className="relative flex items-center gap-2">
            {canReadNotifs && (
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setNotifOpen((o) => !o)}
                  aria-label="Order & CRM Notifications"
                  className="relative rounded-lg border border-[var(--border-subtle)] p-2 hover:bg-[var(--bg-subtle)]"
                >
                  <Bell className="h-4 w-4" />
                  {notifications.filter((n) => !n.is_read).length > 0 && (
                    <span className="absolute -right-1.5 -top-1.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white">
                      {notifications.filter((n) => !n.is_read).length}
                    </span>
                  )}
                </button>

                {notifOpen && (
                  <div className="card-surface absolute right-0 z-50 mt-2 w-80 sm:w-96 p-4 shadow-xl">
                    <div className="flex items-center justify-between gap-2 border-b border-[var(--border-subtle)] pb-2">
                      <span className="text-xs font-bold uppercase tracking-wider">
                        Live Alerts &amp; CRM
                      </span>
                      <div className="flex items-center gap-2">
                        {desktopPerm === 'default' && (
                          <button
                            type="button"
                            onClick={() => void enableDesktopAlerts()}
                            className="text-[11px] font-semibold text-[var(--brand-primary)] hover:underline"
                          >
                            Enable System Popups
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => void markAllRead()}
                          className="inline-flex items-center gap-1 text-[11px] text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                        >
                          <CheckCheck className="h-3.5 w-3.5" />
                          Read all
                        </button>
                      </div>
                    </div>

                    <div className="mt-2 max-h-80 space-y-2 overflow-y-auto text-xs">
                      {notifications.length === 0 ? (
                        <p className="py-4 text-center text-[var(--text-muted)]">No notifications yet.</p>
                      ) : (
                        notifications.map((n) => (
                          <div
                            key={n.id}
                            className={`rounded-lg border p-2.5 ${
                              n.is_read
                                ? 'border-[var(--border-subtle)] opacity-75'
                                : 'border-[var(--brand-primary)] bg-[var(--accent-pastel)]/40'
                            }`}
                          >
                            <div className="flex items-start justify-between gap-2">
                              <p className="font-bold text-[var(--text-primary)]">{n.title}</p>
                              {!n.is_read && (
                                <button
                                  type="button"
                                  onClick={() => void markRead(n.id)}
                                  className="shrink-0 text-[10px] font-semibold text-[var(--brand-primary)] hover:underline"
                                >
                                  Dismiss
                                </button>
                              )}
                            </div>
                            <p className="mt-1 text-[var(--text-muted)]">{n.message}</p>
                            {n.customer_mobile && (
                              <a
                                href={`tel:${n.customer_mobile}`}
                                className="mt-1 inline-block font-semibold text-[var(--brand-primary)] hover:underline"
                              >
                                Call {n.customer_mobile}
                              </a>
                            )}
                            <p className="mt-1 text-[10px] text-[var(--text-muted)]">
                              {new Date(n.created_at).toLocaleString('en-IN')}
                            </p>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}

            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle theme"
              className="rounded-lg border border-[var(--border-subtle)] p-2"
            >
              {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <button
              type="button"
              onClick={async () => {
                await logoutAdmin();
                navigate('/login');
              }}
              className="btn-secondary px-3 py-1.5 text-xs"
            >
              <LogOut className="h-3.5 w-3.5" />
              Logout
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8">
          {!admin.totp_enabled && (
            <div
              role="alert"
              className="no-print mb-5 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-100"
            >
              <span>
                <strong>Security Recommended:</strong> Enable TOTP Two-Factor Authentication (2FA) on your admin account. It is mandatory in production.
              </span>
              <Link
                to="/admin/settings"
                className="font-bold underline hover:opacity-80"
              >
                Enable 2FA →
              </Link>
            </div>
          )}
          {accessDenied ? (
            <div className="card-surface mx-auto max-w-lg p-8 text-center">
              <h1 className="text-2xl font-bold">Access Restricted</h1>
              <p className="mt-2 text-sm text-[var(--text-muted)]">
                Your account does not currently have permission to open <strong>{currentNav?.label}</strong>. Contact a Super Admin to enable this tab.
              </p>
              <Link to="/admin/dashboard" className="btn-primary mt-5 inline-flex text-xs">
                Back to Dashboard
              </Link>
            </div>
          ) : (
            children
          )}
        </main>
      </div>
    </div>
  );
}
