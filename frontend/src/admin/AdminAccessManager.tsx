import React, { useCallback, useEffect, useState } from 'react';
import { Edit3, Eye, EyeOff, KeyRound, Lock, ShieldCheck, UserPlus, Users } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useToast } from '../context/ToastContext';
import type { AdminAccountItem, AdminUser } from '../types';

const RECOMMENDED_ADMIN_SEATS = [
  '1. Owner / Super Admin',
  '2. Store Manager',
  '3. Orders Desk Staff',
  '4. Inventory & Stock Lead',
  '5. CRM & Coupons Coordinator',
  '6. Support / Backup Admin',
];

const FEATURE_TABS: Array<{ key: string; label: string; perms: string[] }> = [
  { key: 'orders', label: 'Orders', perms: ['orders.read', 'orders.update'] },
  { key: 'products', label: 'Products & Reviews', perms: ['products.read', 'products.write'] },
  { key: 'inventory', label: 'Inventory', perms: ['inventory.read', 'inventory.adjust'] },
  { key: 'coupons', label: 'Coupons, Offers & Spin Wheel', perms: ['coupons.manage'] },
  { key: 'content', label: 'Ingredients & Our Story', perms: ['content.manage'] },
  { key: 'homepage', label: 'Homepage (Banners / Ticker / Videos / Festivals / Pages)', perms: ['homepage.manage'] },
  { key: 'customers', label: 'Customers', perms: ['customers.read', 'customers.manage'] },
  { key: 'crm', label: 'CRM & Alerts', perms: ['crm.manage', 'notifications.read'] },
  { key: 'reports', label: 'Reports & Exports', perms: ['reports.read'] },
  { key: 'audit', label: 'Audit Logs', perms: ['audit.read'] },
  { key: 'settings', label: 'Store Settings (excl. Theme Colours)', perms: ['settings.manage'] },
];

function toggleFeaturePerms(current: string[], perms: string[]): string[] {
  const hasAll = perms.every((p) => current.includes(p));
  if (hasAll) {
    return current.filter((p) => !perms.includes(p));
  }
  return Array.from(new Set([...current, ...perms]));
}

function isFeatureEnabled(current: string[], perms: string[]): boolean {
  return perms.every((p) => current.includes(p));
}

export function AdminAccessManager() {
  const { admin, refreshAdmin, hasPermission } = useAdminAuth();
  const { showToast } = useToast();
  const canManageAdmins = hasPermission('admins.manage');

  // Own Credentials (username, email & password)
  const [credDisplayName, setCredDisplayName] = useState('');
  const [credUsername, setCredUsername] = useState('');
  const [credEmail, setCredEmail] = useState('');
  const [credCurrentPw, setCredCurrentPw] = useState('');
  const [credNewPw, setCredNewPw] = useState('');
  const [credConfirmPw, setCredConfirmPw] = useState('');
  const [credTotp, setCredTotp] = useState('');
  const [showMyPw, setShowMyPw] = useState(false);
  const [savingCreds, setSavingCreds] = useState(false);

  // Admin Team Creation & Maintenance (Super Admin only)
  const [team, setTeam] = useState<AdminAccountItem[]>([]);
  const [newAdmName, setNewAdmName] = useState('');
  const [newAdmUsername, setNewAdmUsername] = useState('');
  const [newAdmEmail, setNewAdmEmail] = useState('');
  const [newAdmPw, setNewAdmPw] = useState('');
  const [showNewAdmPw, setShowNewAdmPw] = useState(false);
  const [newAdmRole, setNewAdmRole] = useState<'store_manager' | 'order_staff' | 'super_admin'>(
    'store_manager',
  );
  const [newAdmUseCustom, setNewAdmUseCustom] = useState(true);
  const [newAdmPerms, setNewAdmPerms] = useState<string[]>([
    'orders.read',
    'orders.update',
    'products.read',
    'products.write',
    'inventory.read',
    'inventory.adjust',
  ]);
  const [creatingAdmin, setCreatingAdmin] = useState(false);

  // Edit / Maintain Existing Team Admin Credentials
  const [editingMemberId, setEditingMemberId] = useState<string | null>(null);
  const [editDisplayName, setEditDisplayName] = useState('');
  const [editUsername, setEditUsername] = useState('');
  const [editRole, setEditRole] = useState<'store_manager' | 'order_staff' | 'super_admin'>(
    'store_manager',
  );
  const [editPassword, setEditPassword] = useState('');
  const [editUseDefaults, setEditUseDefaults] = useState(false);
  const [editPerms, setEditPerms] = useState<string[]>([]);
  const [savingMember, setSavingMember] = useState(false);

  useEffect(() => {
    if (admin) {
      setCredDisplayName(admin.display_name || '');
      setCredUsername(admin.username || '');
      setCredEmail(admin.email || '');
    }
  }, [admin]);

  const loadTeam = useCallback(async () => {
    if (!canManageAdmins) {
      setTeam([]);
      return;
    }
    const rows = await apiFetch<AdminAccountItem[]>('/api/v1/admin/users').catch(() => []);
    setTeam(Array.isArray(rows) ? rows : []);
  }, [canManageAdmins]);

  useEffect(() => {
    void loadTeam();
  }, [loadTeam]);

  const handleUpdateCredentials = async (e: React.FormEvent) => {
    e.preventDefault();
    if (credNewPw && credNewPw !== credConfirmPw) {
      showToast('New password and confirmation do not match.', 'error');
      return;
    }
    setSavingCreds(true);
    try {
      await apiFetch<AdminUser>('/api/v1/admin/auth/credentials', {
        method: 'PATCH',
        body: JSON.stringify({
          current_password: credCurrentPw,
          display_name: credDisplayName.trim() || null,
          username: credUsername.trim() || null,
          email: credEmail.trim() || null,
          new_password: credNewPw || null,
          confirm_password: credConfirmPw || null,
          totp_code: credTotp.trim() || null,
        }),
      });
      await refreshAdmin();
      await loadTeam();
      setCredCurrentPw('');
      setCredNewPw('');
      setCredConfirmPw('');
      setCredTotp('');
      showToast('Your admin username, email & password credentials have been updated.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update credentials.', 'error');
    } finally {
      setSavingCreds(false);
    }
  };

  const handleCreateAdmin = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreatingAdmin(true);
    try {
      await apiFetch<AdminAccountItem>('/api/v1/admin/users', {
        method: 'POST',
        body: JSON.stringify({
          display_name: newAdmName.trim(),
          username: newAdmUsername.trim(),
          email: newAdmEmail.trim(),
          password: newAdmPw,
          role_name: newAdmRole,
          is_active: true,
          custom_permissions:
            newAdmRole !== 'super_admin' && newAdmUseCustom ? newAdmPerms : null,
        }),
      });
      setNewAdmName('');
      setNewAdmUsername('');
      setNewAdmEmail('');
      setNewAdmPw('');
      await loadTeam();
      showToast('New admin login account created & hashed securely (SHA-512 + Argon2id).', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to create admin account.', 'error');
    } finally {
      setCreatingAdmin(false);
    }
  };

  const startEditMember = (member: AdminAccountItem) => {
    setEditingMemberId(member.id);
    setEditDisplayName(member.display_name || '');
    setEditUsername(member.username || '');
    setEditRole(
      (member.role === 'super_admin' || member.role === 'order_staff'
        ? member.role
        : 'store_manager') as 'store_manager' | 'order_staff' | 'super_admin',
    );
    setEditPassword('');
    setEditUseDefaults(false);
    setEditPerms(member.custom_permissions ?? member.effective_permissions ?? []);
  };

  const handleSaveMemberUpdate = async (e: React.FormEvent, member: AdminAccountItem) => {
    e.preventDefault();
    setSavingMember(true);
    try {
      await apiFetch<AdminAccountItem>(`/api/v1/admin/users/${member.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          display_name: editDisplayName.trim() || null,
          username: editUsername.trim() || null,
          role_name: member.id === admin?.id ? undefined : editRole,
          new_password: editPassword.trim() || null,
          use_role_defaults: editRole !== 'super_admin' && editUseDefaults,
          custom_permissions:
            editRole !== 'super_admin' && !editUseDefaults ? editPerms : null,
        }),
      });
      setEditingMemberId(null);
      setEditPassword('');
      if (member.id === admin?.id) {
        await refreshAdmin();
      }
      await loadTeam();
      showToast(`Updated credentials & role for ${editUsername || member.display_name}.`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update admin account.', 'error');
    } finally {
      setSavingMember(false);
    }
  };

  const handleToggleAdminActive = async (member: AdminAccountItem) => {
    try {
      await apiFetch(`/api/v1/admin/users/${member.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active: !member.is_active }),
      });
      await loadTeam();
      showToast(`Admin account ${!member.is_active ? 'enabled' : 'disabled'}.`, 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update admin status.', 'error');
    }
  };

  const activeAdminCount = team.filter((m) => m.is_active).length;

  return (
    <section
      className="grid gap-8 lg:grid-cols-2"
      aria-labelledby="admin-credentials-team-heading"
    >
      {/* Left Card: Self-Service Username & Password Change */}
      <form onSubmit={handleUpdateCredentials} className="card-surface space-y-4 p-6">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2 text-[var(--brand-primary)]">
            <KeyRound className="h-5 w-5 shrink-0" />
            <div>
              <h2
                id="admin-credentials-team-heading"
                className="text-xl font-bold text-[var(--text-primary)]"
              >
                Change My Admin Username &amp; Password
              </h2>
              <p className="text-xs text-[var(--text-muted)]">
                Stored with HMAC-SHA512 lookup digests and HMAC-SHA512 + Argon2id password hashes.
              </p>
            </div>
          </div>
          <span className="rounded-full bg-[var(--accent-pastel)] px-2.5 py-0.5 text-[11px] font-bold text-[var(--brand-primary)]">
            {admin?.role}
          </span>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="adm-self-display" className="block text-xs font-semibold">
              Display Name
            </label>
            <input
              id="adm-self-display"
              type="text"
              value={credDisplayName}
              onChange={(e) => setCredDisplayName(e.target.value)}
              className="input-field mt-1 text-sm"
            />
          </div>
          <div>
            <label htmlFor="adm-self-username" className="block text-xs font-semibold">
              Admin Username (for Sign-In)
            </label>
            <input
              id="adm-self-username"
              type="text"
              placeholder="owner_admin"
              value={credUsername}
              onChange={(e) => setCredUsername(e.target.value)}
              className="input-field mt-1 text-sm"
            />
          </div>
          <div className="sm:col-span-2">
            <label htmlFor="adm-self-email" className="block text-xs font-semibold">
              Admin Login Email
            </label>
            <input
              id="adm-self-email"
              type="email"
              value={credEmail}
              onChange={(e) => setCredEmail(e.target.value)}
              className="input-field mt-1 text-sm"
            />
          </div>
          <div className="sm:col-span-2">
            <div className="flex items-center justify-between">
              <label htmlFor="adm-self-cur-pw" className="block text-xs font-semibold">
                Current Password *
              </label>
              <button
                type="button"
                onClick={() => setShowMyPw((s) => !s)}
                className="inline-flex items-center gap-1 text-[11px] text-[var(--brand-primary)] hover:underline"
              >
                {showMyPw ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                {showMyPw ? 'Hide Passwords' : 'Show Passwords'}
              </button>
            </div>
            <input
              id="adm-self-cur-pw"
              type={showMyPw ? 'text' : 'password'}
              required
              value={credCurrentPw}
              onChange={(e) => setCredCurrentPw(e.target.value)}
              className="input-field mt-1 text-sm"
            />
          </div>
          <div>
            <label htmlFor="adm-self-new-pw" className="block text-xs font-semibold">
              New Password (Optional)
            </label>
            <input
              id="adm-self-new-pw"
              type={showMyPw ? 'text' : 'password'}
              minLength={10}
              placeholder="10+ chars, Aa1!"
              value={credNewPw}
              onChange={(e) => setCredNewPw(e.target.value)}
              className="input-field mt-1 text-sm"
            />
          </div>
          <div>
            <label htmlFor="adm-self-conf-pw" className="block text-xs font-semibold">
              Confirm New Password
            </label>
            <input
              id="adm-self-conf-pw"
              type={showMyPw ? 'text' : 'password'}
              minLength={10}
              value={credConfirmPw}
              onChange={(e) => setCredConfirmPw(e.target.value)}
              className="input-field mt-1 text-sm"
            />
          </div>
          {admin?.totp_enabled && (
            <div className="sm:col-span-2">
              <label htmlFor="adm-self-totp" className="block text-xs font-semibold">
                Current TOTP 2FA Code *
              </label>
              <input
                id="adm-self-totp"
                type="text"
                inputMode="numeric"
                maxLength={6}
                required
                value={credTotp}
                onChange={(e) => setCredTotp(e.target.value)}
                className="input-field mt-1 text-sm"
              />
            </div>
          )}
        </div>
        <button type="submit" disabled={savingCreds} className="btn-primary text-xs">
          {savingCreds ? 'Updating...' : 'Save My Admin Credentials'}
        </button>
      </form>

      {/* Right Card: Super-Admin Only Multi-Admin Creation & Maintenance (Supports 5-6+ Admins) */}
      {canManageAdmins ? (
        <div className="card-surface space-y-4 p-6">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="flex items-center gap-2 text-[var(--brand-primary)]">
              <UserPlus className="h-5 w-5 shrink-0" />
              <div>
                <h2 className="text-xl font-bold text-[var(--text-primary)]">
                  Create &amp; Maintain Admin Accounts (5–6+ Team Access)
                </h2>
                <p className="text-xs text-[var(--text-muted)]">
                  Restricted to Super Admin (`admins.manage`). Create and maintain 5 to 6+ admin or
                  staff logins with scoped RBAC permissions.
                </p>
              </div>
            </div>
            <span className="inline-flex items-center gap-1 rounded-full bg-[var(--accent-pastel)] px-3 py-1 text-xs font-bold text-[var(--brand-primary)]">
              <Users className="h-3.5 w-3.5" />
              {activeAdminCount} Active / {Math.max(6, activeAdminCount)} Target Seats
            </span>
          </div>

          <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/55 p-3 text-[11px] text-[var(--text-muted)]">
            <p className="font-semibold text-[var(--text-primary)]">
              Recommended 5–6+ Admin Role Coverage:
            </p>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {RECOMMENDED_ADMIN_SEATS.map((seat, idx) => (
                <span
                  key={seat}
                  className={`rounded-full px-2 py-0.5 ${
                    idx < activeAdminCount
                      ? 'bg-red-100 font-semibold text-red-900 dark:bg-red-950 dark:text-red-200'
                      : 'border border-[var(--border-subtle)] bg-[var(--bg-surface)]'
                  }`}
                >
                  {seat}
                </span>
              ))}
            </div>
          </div>

          <form
            onSubmit={handleCreateAdmin}
            className="grid gap-3 border-b border-[var(--border-subtle)] pb-4 sm:grid-cols-2"
          >
            <div>
              <label htmlFor="new-adm-name" className="block text-xs font-semibold">
                Display Name *
              </label>
              <input
                id="new-adm-name"
                type="text"
                required
                placeholder="e.g. Inventory Lead"
                value={newAdmName}
                onChange={(e) => setNewAdmName(e.target.value)}
                className="input-field mt-1 text-sm"
              />
            </div>
            <div>
              <label htmlFor="new-adm-uname" className="block text-xs font-semibold">
                Login Username *
              </label>
              <input
                id="new-adm-uname"
                type="text"
                required
                placeholder="inventory_admin"
                value={newAdmUsername}
                onChange={(e) => setNewAdmUsername(e.target.value)}
                className="input-field mt-1 text-sm"
              />
            </div>
            <div>
              <label htmlFor="new-adm-email" className="block text-xs font-semibold">
                Email *
              </label>
              <input
                id="new-adm-email"
                type="email"
                required
                placeholder="inventory@karnatikorganics.local"
                value={newAdmEmail}
                onChange={(e) => setNewAdmEmail(e.target.value)}
                className="input-field mt-1 text-sm"
              />
            </div>
            <div>
              <label htmlFor="new-adm-role" className="block text-xs font-semibold">
                Role &amp; Permissions
              </label>
              <select
                id="new-adm-role"
                value={newAdmRole}
                onChange={(e) =>
                  setNewAdmRole(e.target.value as 'store_manager' | 'order_staff' | 'super_admin')
                }
                className="input-field mt-1 text-sm"
              >
                <option value="store_manager">Admin Manager (Orders, Products, CRM, Coupons)</option>
                <option value="order_staff">Delivery Person / Order Staff (OTP Delivery &amp; Orders)</option>
                <option value="super_admin">Super Admin (Owner, Investments, Reset &amp; Teams)</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <div className="flex items-center justify-between">
                <label htmlFor="new-adm-pw" className="block text-xs font-semibold">
                  Initial Password (10+ chars, upper/lower/digit/symbol) *
                </label>
                <button
                  type="button"
                  onClick={() => setShowNewAdmPw((s) => !s)}
                  className="inline-flex items-center gap-1 text-[11px] text-[var(--brand-primary)] hover:underline"
                >
                  {showNewAdmPw ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                  {showNewAdmPw ? 'Hide' : 'Show'}
                </button>
              </div>
              <input
                id="new-adm-pw"
                type={showNewAdmPw ? 'text' : 'password'}
                required
                minLength={10}
                value={newAdmPw}
                onChange={(e) => setNewAdmPw(e.target.value)}
                className="input-field mt-1 text-sm"
              />
            </div>
            {newAdmRole !== 'super_admin' && (
              <div className="sm:col-span-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/50 p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-bold">Select Sidebar Tabs / Features</span>
                  <label className="flex items-center gap-1.5 text-[11px]">
                    <input
                      type="checkbox"
                      checked={newAdmUseCustom}
                      onChange={(e) => setNewAdmUseCustom(e.target.checked)}
                    />
                    Custom selection (uncheck for role defaults)
                  </label>
                </div>
                {newAdmUseCustom && (
                  <div className="mt-2 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                    {FEATURE_TABS.map((tab) => (
                      <label key={tab.key} className="flex items-center gap-2 text-[11px]">
                        <input
                          type="checkbox"
                          checked={isFeatureEnabled(newAdmPerms, tab.perms)}
                          onChange={() =>
                            setNewAdmPerms((prev) => toggleFeaturePerms(prev, tab.perms))
                          }
                        />
                        <span>{tab.label}</span>
                      </label>
                    ))}
                  </div>
                )}
              </div>
            )}
            <div className="sm:col-span-2">
              <button type="submit" disabled={creatingAdmin} className="btn-primary text-xs">
                {creatingAdmin ? 'Creating Account...' : 'Create Admin Account'}
              </button>
            </div>
          </form>

          <div className="max-h-72 space-y-2 overflow-y-auto pr-1 text-xs">
            {team.map((m) => (
              <div
                key={m.id}
                className="rounded-xl border border-[var(--border-subtle)] p-2.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold">
                      {m.display_name}{' '}
                      <span className="font-mono text-[var(--brand-primary)]">
                        @{m.username || 'no-username'}
                      </span>
                    </p>
                    <p className="text-[var(--text-muted)]">
                      {m.email} &bull; {m.role} &bull; {m.totp_enabled ? '2FA On' : '2FA Off'} &bull;{' '}
                      {m.is_active ? 'Active' : 'Disabled'}
                    </p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() =>
                        editingMemberId === m.id ? setEditingMemberId(null) : startEditMember(m)
                      }
                      className="btn-secondary px-2.5 py-1 text-xs"
                    >
                      <Edit3 className="h-3 w-3" />
                      {editingMemberId === m.id ? 'Close' : 'Edit'}
                    </button>
                    <button
                      type="button"
                      disabled={m.id === admin?.id}
                      onClick={() => void handleToggleAdminActive(m)}
                      className="btn-secondary px-2.5 py-1 text-xs disabled:opacity-40"
                    >
                      {m.is_active ? 'Disable' : 'Enable'}
                    </button>
                  </div>
                </div>

                {editingMemberId === m.id && (
                  <form
                    onSubmit={(e) => void handleSaveMemberUpdate(e, m)}
                    className="mt-3 grid gap-2 border-t border-[var(--border-subtle)] pt-3 sm:grid-cols-2"
                  >
                    <input
                      type="text"
                      placeholder="Display Name"
                      value={editDisplayName}
                      onChange={(e) => setEditDisplayName(e.target.value)}
                      className="input-field py-1.5 text-xs"
                    />
                    <input
                      type="text"
                      placeholder="Username"
                      value={editUsername}
                      onChange={(e) => setEditUsername(e.target.value)}
                      className="input-field py-1.5 text-xs"
                    />
                    <select
                      disabled={m.id === admin?.id}
                      value={editRole}
                      onChange={(e) =>
                        setEditRole(
                          e.target.value as 'store_manager' | 'order_staff' | 'super_admin',
                        )
                      }
                      className="input-field py-1.5 text-xs disabled:opacity-60"
                    >
                      <option value="store_manager">Admin Manager</option>
                      <option value="order_staff">Delivery Person / Order Staff</option>
                      <option value="super_admin">Super Admin</option>
                    </select>
                    <input
                      type="password"
                      minLength={10}
                      placeholder="Reset Password (Optional, 10+ chars)"
                      value={editPassword}
                      onChange={(e) => setEditPassword(e.target.value)}
                      className="input-field py-1.5 text-xs"
                    />
                    {editRole !== 'super_admin' && m.id !== admin?.id && (
                      <div className="sm:col-span-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/40 p-2.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-[11px] font-bold">Allowed Tabs / Features</span>
                          <label className="flex items-center gap-1.5 text-[10px]">
                            <input
                              type="checkbox"
                              checked={editUseDefaults}
                              onChange={(e) => setEditUseDefaults(e.target.checked)}
                            />
                            Reset to role defaults
                          </label>
                        </div>
                        {!editUseDefaults && (
                          <div className="mt-2 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                            {FEATURE_TABS.map((tab) => (
                              <label key={tab.key} className="flex items-center gap-2 text-[11px]">
                                <input
                                  type="checkbox"
                                  checked={isFeatureEnabled(editPerms, tab.perms)}
                                  onChange={() =>
                                    setEditPerms((prev) => toggleFeaturePerms(prev, tab.perms))
                                  }
                                />
                                <span>{tab.label}</span>
                              </label>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                    <div className="sm:col-span-2">
                      <button
                        type="submit"
                        disabled={savingMember}
                        className="btn-primary px-3 py-1 text-xs"
                      >
                        {savingMember ? 'Saving...' : 'Save Member Changes'}
                      </button>
                    </div>
                  </form>
                )}
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="card-surface flex flex-col justify-center space-y-2 p-6 text-sm">
          <div className="flex items-center gap-2 text-[var(--brand-primary)]">
            <Lock className="h-5 w-5" />
            <h2 className="text-lg font-bold text-[var(--text-primary)]">
              Create &amp; Maintain Admin Accounts
            </h2>
          </div>
          <p className="text-xs text-[var(--text-muted)]">
            Only a <strong>Super Admin</strong> (<code>admins.manage</code> permission) can create
            additional admin accounts or modify another admin&apos;s credentials. You can still
            update your own login username and password using the form on the left.
          </p>
          <div className="flex items-center gap-1.5 pt-1 text-xs font-medium text-[var(--brand-primary)]">
            <ShieldCheck className="h-4 w-4" />
            <span>RBAC protection enforced server-side.</span>
          </div>
        </div>
      )}
    </section>
  );
}
