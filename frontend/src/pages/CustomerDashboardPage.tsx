import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ChevronRight, KeyRound, LogOut, MapPin, Package, Plus, Trash2, User as UserIcon } from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { CustomerLoginCard } from '../components/CustomerLoginCard';
import { OrderStatusBadge } from '../components/OrderStatusBadge';
import { SEOHead } from '../components/SEOHead';
import { useCustomerAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import type { Address, CustomerUser, OrderSummary } from '../types';

type Tab = 'orders' | 'profile' | 'addresses' | 'security';

export function CustomerDashboardPage() {
  const { customer, loading: authLoading, setCustomer, logoutCustomer } = useCustomerAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [tab, setTab] = useState<Tab>('orders');
  const [orders, setOrders] = useState<OrderSummary[]>([]);
  const [addresses, setAddresses] = useState<Address[]>([]);

  // Profile form
  const [fullName, setFullName] = useState('');
  const [mobile, setMobile] = useState('');
  const [profileBusy, setProfileBusy] = useState(false);

  // New Address form
  const [showAddrForm, setShowAddrForm] = useState(false);
  const [recipientName, setRecipientName] = useState('');
  const [addrMobile, setAddrMobile] = useState('');
  const [line1, setLine1] = useState('');
  const [line2, setLine2] = useState('');
  const [city, setCity] = useState('');
  const [stateName, setStateName] = useState('Karnataka');
  const [postalCode, setPostalCode] = useState('');
  const [addrBusy, setAddrBusy] = useState(false);

  // Password form
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [pwBusy, setPwBusy] = useState(false);

  const loadAccountData = async () => {
    if (!customer) return;
    setFullName(customer.full_name);
    setMobile(customer.mobile_number);
    setRecipientName(customer.full_name);
    setAddrMobile(customer.mobile_number);
    const [ordRows, addrRows] = await Promise.all([
      apiFetch<OrderSummary[]>('/api/v1/orders'),
      apiFetch<Address[]>('/api/v1/account/addresses'),
    ]);
    setOrders(ordRows);
    setAddresses(addrRows);
  };

  useEffect(() => {
    if (customer) {
      void loadAccountData();
    }
  }, [customer]);

  if (authLoading) {
    return (
      <div className="mx-auto max-w-md px-4 py-14">
        <div className="card-surface h-64 animate-pulse bg-[var(--bg-subtle)]" />
      </div>
    );
  }

  if (!customer) {
    return (
      <>
        <SEOHead
          title="My Account"
          description="Sign in to your Karnatik Organics account to view orders, addresses, and profile details."
          canonicalPath="/account"
          noIndex
        />
        <div className="mx-auto max-w-md px-4 py-12 sm:px-6">
          <nav aria-label="Breadcrumb" className="mb-4 flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
            <Link to="/" className="hover:text-[var(--text-primary)]">
              Home
            </Link>
            <ChevronRight className="h-3.5 w-3.5" />
            <span className="font-semibold text-[var(--text-primary)]">My Account</span>
          </nav>
          <CustomerLoginCard />
        </div>
      </>
    );
  }

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setProfileBusy(true);
    try {
      const updated = await apiFetch<CustomerUser>('/api/v1/account/profile', {
        method: 'PATCH',
        body: JSON.stringify({ full_name: fullName.trim(), mobile_number: mobile.trim() }),
      });
      setCustomer(updated);
      showToast('Profile updated.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update profile.', 'error');
    } finally {
      setProfileBusy(false);
    }
  };

  const handleAddAddress = async (e: React.FormEvent) => {
    e.preventDefault();
    setAddrBusy(true);
    try {
      await apiFetch<Address>('/api/v1/account/addresses', {
        method: 'POST',
        body: JSON.stringify({
          recipient_name: recipientName.trim(),
          mobile_number: addrMobile.trim(),
          address_line1: line1.trim(),
          address_line2: line2.trim() || null,
          city: city.trim(),
          state: stateName.trim(),
          postal_code: postalCode.trim(),
          is_default: addresses.length === 0,
        }),
      });
      setLine1('');
      setLine2('');
      setCity('');
      setPostalCode('');
      setShowAddrForm(false);
      showToast('Delivery address saved.', 'success');
      await loadAccountData();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to save address.', 'error');
    } finally {
      setAddrBusy(false);
    }
  };

  const handleDeleteAddress = async (id: string) => {
    try {
      await apiFetch(`/api/v1/account/addresses/${id}`, { method: 'DELETE' });
      setAddresses((prev) => prev.filter((a) => a.id !== id));
      showToast('Address removed.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to remove address.', 'error');
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      showToast('New passwords do not match.', 'error');
      return;
    }
    setPwBusy(true);
    try {
      await apiFetch('/api/v1/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: confirmPassword,
        }),
      });
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      showToast('Password changed successfully.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update password.', 'error');
    } finally {
      setPwBusy(false);
    }
  };

  return (
    <>
      <SEOHead
        title="My Account"
        description="Manage your Karnatik Organics profile, delivery addresses, orders, and password."
        canonicalPath="/account"
        noIndex
      />

      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[var(--border-subtle)] pb-6">
          <div>
            <h1 className="text-3xl font-bold">Welcome, {customer.full_name}</h1>
            <p className="mt-1 text-sm text-[var(--text-muted)]">
              {customer.email} • {customer.mobile_number}
            </p>
          </div>
          <button
            type="button"
            onClick={async () => {
              await logoutCustomer();
              navigate('/');
            }}
            className="btn-secondary text-xs"
          >
            <LogOut className="h-4 w-4" />
            Log Out
          </button>
        </div>

        <div className="mt-8 grid gap-8 lg:grid-cols-4">
          <nav aria-label="Account sections" className="flex flex-col gap-1.5">
            {[
              { id: 'orders' as Tab, label: 'My Orders', Icon: Package },
              { id: 'profile' as Tab, label: 'Profile Details', Icon: UserIcon },
              { id: 'addresses' as Tab, label: 'Saved Addresses', Icon: MapPin },
              { id: 'security' as Tab, label: 'Change Password', Icon: KeyRound },
            ].map(({ id, label, Icon }) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={`flex items-center gap-2.5 rounded-xl px-4 py-2.5 text-left text-sm font-semibold transition-colors ${
                  tab === id
                    ? 'bg-[var(--brand-primary)] text-white dark:text-slate-950'
                    : 'hover:bg-[var(--bg-subtle)]'
                }`}
              >
                <Icon className="h-4 w-4" />
                {label}
              </button>
            ))}
          </nav>

          <div className="lg:col-span-3">
            {tab === 'orders' && (
              <div className="space-y-4">
                <h2 className="text-2xl font-bold">Order History</h2>
                {orders.length === 0 ? (
                  <div className="card-surface p-8 text-center">
                    <p className="text-sm text-[var(--text-muted)]">
                      You have not placed any orders yet.
                    </p>
                    <Link to="/shop" className="btn-primary mt-4">
                      Shop Handmade Soaps
                    </Link>
                  </div>
                ) : (
                  orders.map((ord) => (
                    <div
                      key={ord.id}
                      className="card-surface flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-serif text-lg font-bold">{ord.order_number}</span>
                          <OrderStatusBadge status={ord.status} />
                          <OrderStatusBadge status={ord.payment_status} />
                        </div>
                        <p className="mt-1 text-xs text-[var(--text-muted)]">
                          {new Date(ord.created_at).toLocaleString('en-IN')} • {ord.item_count} item(s) •{' '}
                          Total: <strong className="text-[var(--text-primary)]">{formatInr(ord.total_inr)}</strong>
                        </p>
                      </div>
                      <div className="flex gap-2">
                        <Link
                          to={`/order-confirmation/${ord.order_number}`}
                          className="btn-secondary px-3 py-1.5 text-xs"
                        >
                          Details
                        </Link>
                        <Link
                          to={`/orders/${ord.order_number}/track`}
                          className="btn-primary px-3 py-1.5 text-xs"
                        >
                          Track Delivery
                        </Link>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}

            {tab === 'profile' && (
              <div className="card-surface max-w-xl p-6">
                <h2 className="text-2xl font-bold">Profile Details</h2>
                <form onSubmit={handleSaveProfile} className="mt-5 space-y-4">
                  <div>
                    <label className="block text-xs font-semibold">Email Address (Read-only)</label>
                    <input
                      type="email"
                      disabled
                      value={customer.email}
                      className="input-field mt-1 opacity-70"
                    />
                  </div>
                  <div>
                    <label htmlFor="prof-name" className="block text-xs font-semibold">
                      Full Name
                    </label>
                    <input
                      id="prof-name"
                      type="text"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <div>
                    <label htmlFor="prof-mobile" className="block text-xs font-semibold">
                      Mobile Number
                    </label>
                    <input
                      id="prof-mobile"
                      type="tel"
                      required
                      value={mobile}
                      onChange={(e) => setMobile(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <button type="submit" disabled={profileBusy} className="btn-primary">
                    {profileBusy ? 'Saving...' : 'Save Changes'}
                  </button>
                </form>
              </div>
            )}

            {tab === 'addresses' && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-2xl font-bold">Saved Addresses</h2>
                  <button
                    type="button"
                    onClick={() => setShowAddrForm((s) => !s)}
                    className="btn-primary px-3 py-1.5 text-xs"
                  >
                    <Plus className="h-4 w-4" />
                    Add Address
                  </button>
                </div>

                {showAddrForm && (
                  <form onSubmit={handleAddAddress} className="card-surface grid gap-3 p-5 sm:grid-cols-2">
                    <input
                      type="text"
                      required
                      placeholder="Recipient Name"
                      value={recipientName}
                      onChange={(e) => setRecipientName(e.target.value)}
                      className="input-field"
                    />
                    <input
                      type="tel"
                      required
                      placeholder="Mobile Number"
                      value={addrMobile}
                      onChange={(e) => setAddrMobile(e.target.value)}
                      className="input-field"
                    />
                    <input
                      type="text"
                      required
                      placeholder="Address Line 1"
                      value={line1}
                      onChange={(e) => setLine1(e.target.value)}
                      className="input-field sm:col-span-2"
                    />
                    <input
                      type="text"
                      placeholder="Address Line 2 (Optional)"
                      value={line2}
                      onChange={(e) => setLine2(e.target.value)}
                      className="input-field"
                    />
                    <input
                      type="text"
                      required
                      placeholder="City"
                      value={city}
                      onChange={(e) => setCity(e.target.value)}
                      className="input-field"
                    />
                    <input
                      type="text"
                      required
                      placeholder="State"
                      value={stateName}
                      onChange={(e) => setStateName(e.target.value)}
                      className="input-field"
                    />
                    <input
                      type="text"
                      required
                      pattern="[1-9][0-9]{5}"
                      placeholder="6-digit PIN Code"
                      value={postalCode}
                      onChange={(e) => setPostalCode(e.target.value)}
                      className="input-field"
                    />
                    <div className="sm:col-span-2 flex gap-2">
                      <button type="submit" disabled={addrBusy} className="btn-primary">
                        Save Address
                      </button>
                      <button
                        type="button"
                        onClick={() => setShowAddrForm(false)}
                        className="btn-secondary"
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                )}

                {addresses.length === 0 ? (
                  <div className="card-surface p-6 text-sm text-[var(--text-muted)]">
                    No saved addresses yet.
                  </div>
                ) : (
                  <div className="grid gap-4 sm:grid-cols-2">
                    {addresses.map((addr) => (
                      <div key={addr.id} className="card-surface flex justify-between gap-3 p-4">
                        <div className="text-sm">
                          <p className="font-bold">
                            {addr.recipient_name}{' '}
                            {addr.is_default && (
                              <span className="ml-1 rounded bg-[var(--accent-pastel)] px-1.5 py-0.5 text-[10px] text-[var(--brand-primary)]">
                                Default
                              </span>
                            )}
                          </p>
                          <p className="text-[var(--text-muted)]">
                            {addr.address_line1}
                            {addr.address_line2 ? `, ${addr.address_line2}` : ''}
                          </p>
                          <p className="text-[var(--text-muted)]">
                            {addr.city}, {addr.state} — {addr.postal_code}
                          </p>
                          <p className="text-xs text-[var(--text-muted)]">{addr.mobile_number}</p>
                        </div>
                        <button
                          type="button"
                          aria-label="Delete address"
                          onClick={() => void handleDeleteAddress(addr.id)}
                          className="self-start rounded p-1.5 text-[var(--status-danger)] hover:bg-red-50"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {tab === 'security' && (
              <div className="card-surface max-w-xl p-6">
                <h2 className="text-2xl font-bold">Change Password</h2>
                <form onSubmit={handleChangePassword} className="mt-5 space-y-4">
                  <div>
                    <label htmlFor="cur-pw" className="block text-xs font-semibold">
                      Current Password
                    </label>
                    <input
                      id="cur-pw"
                      type="password"
                      required
                      value={currentPassword}
                      onChange={(e) => setCurrentPassword(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <div>
                    <label htmlFor="new-pw" className="block text-xs font-semibold">
                      New Password
                    </label>
                    <input
                      id="new-pw"
                      type="password"
                      required
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <div>
                    <label htmlFor="conf-pw" className="block text-xs font-semibold">
                      Confirm New Password
                    </label>
                    <input
                      id="conf-pw"
                      type="password"
                      required
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <button type="submit" disabled={pwBusy} className="btn-primary">
                    {pwBusy ? 'Updating...' : 'Update Password'}
                  </button>
                </form>
              </div>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
