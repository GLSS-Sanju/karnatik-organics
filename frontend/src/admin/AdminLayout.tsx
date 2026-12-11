import React, { useEffect, useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Boxes,
  LayoutDashboard,
  Leaf,
  LogOut,
  Menu,
  Moon,
  Package,
  Settings,
  ShieldCheck,
  ShoppingCart,
  Sun,
  Users,
  X,
} from 'lucide-react';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useTheme } from '../context/ThemeContext';

const ADMIN_NAV = [
  { to: '/admin/dashboard', label: 'Dashboard', perm: 'reports.read', Icon: LayoutDashboard },
  { to: '/admin/orders', label: 'Orders', perm: 'orders.read', Icon: ShoppingCart },
  { to: '/admin/products', label: 'Products & Reviews', perm: 'products.read', Icon: Package },
  { to: '/admin/inventory', label: 'Inventory', perm: 'inventory.read', Icon: Boxes },
  { to: '/admin/customers', label: 'Customers', perm: 'customers.read', Icon: Users },
  { to: '/admin/reports', label: 'Reports & Exports', perm: 'reports.read', Icon: BarChart3 },
  { to: '/admin/audit-logs', label: 'Audit Logs', perm: 'audit.read', Icon: ShieldCheck },
  { to: '/admin/settings', label: 'Settings & 2FA', perm: 'settings.manage', Icon: Settings },
];

export function AdminLayout({ children }: { children: React.ReactNode }) {
  const { admin, loading, logoutAdmin, hasPermission } = useAdminAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    if (!loading && !admin) {
      navigate('/admin/login');
    }
  }, [admin, loading, navigate]);

  if (loading || !admin) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-[var(--text-muted)]">
        Verifying administrator session...
      </div>
    );
  }

  const visibleLinks = ADMIN_NAV.filter((item) => hasPermission(item.perm));

  return (
    <div className="flex min-h-screen bg-[var(--bg-primary)]">
      {/* Sidebar */}
      <aside
        className={`no-print fixed inset-y-0 left-0 z-40 w-64 transform border-r border-[var(--border-subtle)] bg-[var(--bg-surface)] transition-transform lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-5 py-4">
          <Link to="/admin/dashboard" className="flex items-center gap-2 font-serif text-lg font-bold">
            <Leaf className="h-5 w-5 text-[var(--brand-primary)]" />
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
          <p className="text-[var(--text-muted)]">Role: {admin.role}</p>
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

          <div className="flex items-center gap-2">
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
                navigate('/admin/login');
              }}
              className="btn-secondary px-3 py-1.5 text-xs"
            >
              <LogOut className="h-3.5 w-3.5" />
              Logout
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
