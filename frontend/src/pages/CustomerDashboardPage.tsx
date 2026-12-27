import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Bell,
  Calendar,
  ChevronRight,
  CreditCard,
  Heart,
  KeyRound,
  Lock,
  LogOut,
  MapPin,
  Package,
  Plus,
  ShieldCheck,
  ShoppingBag,
  Trash2,
  User as UserIcon,
} from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import {
  AddressLocationVerifier,
  type LocationVerificationState,
} from '../components/AddressLocationVerifier';
import { CustomerLoginCard } from '../components/CustomerLoginCard';
import { OrderStatusBadge } from '../components/OrderStatusBadge';
import { SEOHead } from '../components/SEOHead';
import { useCustomerAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { useToast } from '../context/ToastContext';
import type {
  Address,
  CustomerNotification,
  CustomerPaymentPref,
  CustomerUser,
  OrderDetail,
  OrderSummary,
  WishlistItem,
} from '../types';

type Tab =
  | 'orders'
  | 'notifications'
  | 'wishlist'
  | 'profile'
  | 'addresses'
  | 'payments'
  | 'security';

export function CustomerDashboardPage() {
  const { customer, loading: authLoading, setCustomer, logoutCustomer } = useCustomerAuth();
  const { addToCart, refreshCart } = useCart();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [tab, setTab] = useState<Tab>('orders');
  const [orders, setOrders] = useState<OrderSummary[]>([]);
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [notifications, setNotifications] = useState<CustomerNotification[]>([]);
  const [wishlist, setWishlist] = useState<WishlistItem[]>([]);
  const [preferredMethod, setPreferredMethod] = useState<'cod' | 'upi_manual'>('cod');
  const [savedUpiVpa, setSavedUpiVpa] = useState('');
  const [prefBusy, setPrefBusy] = useState(false);
  const [notifBusy, setNotifBusy] = useState(false);

  // Profile form
  const [fullName, setFullName] = useState('');
  const [username, setUsername] = useState('');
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
  const [addrLocationConfirmed, setAddrLocationConfirmed] = useState(false);
  const handleAddrLocationChange = useCallback((state: LocationVerificationState) => {
    setAddrLocationConfirmed(state.confirmed);
  }, []);

  // Password form
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [pwBusy, setPwBusy] = useState(false);

  const loadAccountData = async () => {
    if (!customer) return;
    setFullName(customer.full_name);
    setUsername(customer.username || '');
    setMobile(customer.mobile_number);
    setRecipientName(customer.full_name);
    setAddrMobile(customer.mobile_number);
    const [ordRows, addrRows, notifRows, wishRows, prefData] = await Promise.all([
      apiFetch<OrderSummary[]>('/api/v1/orders').catch(() => []),
      apiFetch<Address[]>('/api/v1/account/addresses').catch(() => []),
      apiFetch<CustomerNotification[]>('/api/v1/account/notifications').catch(() => []),
      apiFetch<WishlistItem[]>('/api/v1/account/wishlist').catch(() => []),
      apiFetch<CustomerPaymentPref>('/api/v1/account/payment-preference').catch(() => null),
    ]);
    setOrders(Array.isArray(ordRows) ? ordRows : []);
    setAddresses(Array.isArray(addrRows) ? addrRows : []);
    const notifs = Array.isArray(notifRows) ? notifRows : [];
    setNotifications(notifs);
    const unread = notifs.filter((n) => !n.is_read).length;
    if (unread > 0) {
      showToast(`You have ${unread} unread order update(s) in Notifications.`, 'info');
    }
    setWishlist(Array.isArray(wishRows) ? wishRows : []);
    if (prefData && typeof prefData === 'object') {
      setPreferredMethod(prefData.preferred_method === 'upi_manual' ? 'upi_manual' : 'cod');
      setSavedUpiVpa(prefData.saved_upi_vpa || '');
    }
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

  const handleBuyAgain = async (orderNumber: string) => {
    try {
      const detail = await apiFetch<OrderDetail>(`/api/v1/orders/${encodeURIComponent(orderNumber)}`);
      let added = 0;
      for (const item of detail.items) {
        try {
          await apiFetch('/api/v1/cart/items', {
            method: 'POST',
            body: JSON.stringify({ product_id: item.product_id, quantity: item.quantity }),
          });
          added += 1;
        } catch {
          // skip inactive or out-of-stock items gracefully
        }
      }
      if (added > 0) {
        await refreshCart();
        showToast(`Added ${added} item(s) from ${orderNumber} to your cart!`, 'success');
        navigate('/cart');
      } else {
        showToast('Those items are currently out of stock or unavailable.', 'info');
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to reorder right now.', 'error');
    }
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setProfileBusy(true);
    try {
      const updated = await apiFetch<CustomerUser>('/api/v1/account/profile', {
        method: 'PATCH',
        body: JSON.stringify({
          full_name: fullName.trim(),
          mobile_number: mobile.trim(),
          username: username.trim().toLowerCase(),
        }),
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
    if (!addrLocationConfirmed) {
      showToast(
        'Please verify your address on the map and confirm both locations match before saving.',
        'error'
      );
      return;
    }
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
      setAddrLocationConfirmed(false);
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

  const handleSavePaymentPref = async (e: React.FormEvent) => {
    e.preventDefault();
    setPrefBusy(true);
    try {
      const updated = await apiFetch<CustomerPaymentPref>('/api/v1/account/payment-preference', {
        method: 'PUT',
        body: JSON.stringify({
          preferred_method: preferredMethod,
          saved_upi_vpa: savedUpiVpa.trim() || null,
        }),
      });
      setPreferredMethod(updated.preferred_method === 'upi_manual' ? 'upi_manual' : 'cod');
      setSavedUpiVpa(updated.saved_upi_vpa || '');
      showToast('Payment preference saved.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save payment preference.', 'error');
    } finally {
      setPrefBusy(false);
    }
  };

  const handleMarkNotificationsRead = async () => {
    setNotifBusy(true);
    try {
      await apiFetch('/api/v1/account/notifications/read-all', { method: 'POST' });
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      showToast('Notifications marked as read.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update notifications.', 'error');
    } finally {
      setNotifBusy(false);
    }
  };

  const handleRemoveWishlist = async (productId: string) => {
    try {
      await apiFetch(`/api/v1/account/wishlist/${productId}`, { method: 'DELETE' });
      setWishlist((prev) => prev.filter((w) => w.product.id !== productId));
      showToast('Removed from wishlist.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update wishlist.', 'error');
    }
  };

  const unreadNotifCount = notifications.filter((n) => !n.is_read).length;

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
              { id: 'orders' as Tab, label: 'My Orders', Icon: Package, badge: 0 },
              {
                id: 'notifications' as Tab,
                label: 'Notifications',
                Icon: Bell,
                badge: unreadNotifCount,
              },
              { id: 'wishlist' as Tab, label: 'Wishlist', Icon: Heart, badge: wishlist.length },
              { id: 'profile' as Tab, label: 'Profile Details', Icon: UserIcon, badge: 0 },
              { id: 'addresses' as Tab, label: 'Saved Addresses', Icon: MapPin, badge: 0 },
              {
                id: 'payments' as Tab,
                label: 'Payment Preferences',
                Icon: CreditCard,
                badge: 0,
              },
              { id: 'security' as Tab, label: 'Change Password', Icon: KeyRound, badge: 0 },
            ].map(({ id, label, Icon, badge }) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={`flex items-center justify-between gap-2.5 rounded-xl px-4 py-2.5 text-left text-sm font-semibold transition-colors ${
                  tab === id
                    ? 'bg-[var(--brand-primary)] text-white dark:text-slate-950'
                    : 'hover:bg-[var(--bg-subtle)]'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4" />
                  {label}
                </span>
                {badge > 0 && (
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                      tab === id
                        ? 'bg-white/20 text-white'
                        : 'bg-[var(--accent-pastel)] text-[var(--brand-primary)]'
                    }`}
                  >
                    {badge}
                  </span>
                )}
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
                          {ord.can_cancel === false &&
                            ord.status !== 'cancelled' &&
                            ord.status !== 'delivered' && (
                              <span
                                title={
                                  ord.cancel_locked_reason ||
                                  '24-hour cancellation window closed.'
                                }
                                className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700"
                              >
                                <Lock className="h-3 w-3" />
                                Cancel Locked
                              </span>
                            )}
                        </div>
                        <p className="mt-1 text-xs text-[var(--text-muted)]">
                          {new Date(ord.created_at).toLocaleString('en-IN')} • {ord.item_count} item(s) •{' '}
                          Total: <strong className="text-[var(--text-primary)]">{formatInr(ord.total_inr)}</strong>
                        </p>
                        {(ord.expected_delivery_date || ord.tracking_location || ord.tracking_stage) && (
                          <p className="mt-1 flex flex-wrap items-center gap-3 text-[11px] text-[var(--brand-primary)]">
                            {ord.expected_delivery_date && (
                              <span className="inline-flex items-center gap-1">
                                <Calendar className="h-3 w-3" />
                                Expected:{' '}
                                {new Date(ord.expected_delivery_date).toLocaleDateString('en-IN', {
                                  day: 'numeric',
                                  month: 'short',
                                  year: 'numeric',
                                })}
                              </span>
                            )}
                            {ord.tracking_stage && <span>Stage: {ord.tracking_stage}</span>}
                            {ord.tracking_location && <span>Location: {ord.tracking_location}</span>}
                          </p>
                        )}
                        {ord.customer_delivery_otp &&
                          ord.status !== 'delivered' &&
                          ord.status !== 'cancelled' && (
                            <div className="mt-2 inline-flex flex-wrap items-center gap-2 rounded-lg border border-red-300 bg-red-50 px-3 py-1.5 text-xs text-red-950 dark:border-red-800 dark:bg-red-950/60 dark:text-red-200">
                              <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
                              <span className="font-semibold">Delivery OTP:</span>
                              <span className="font-mono text-sm font-bold tracking-widest">
                                {ord.customer_delivery_otp}
                              </span>
                              <span className="text-[11px] opacity-80">
                                (Share at doorstep on delivery)
                              </span>
                            </div>
                          )}
                        {ord.delivery_otp_verified_at && (
                          <p className="mt-1.5 inline-flex items-center gap-1 text-[11px] font-semibold text-red-700 dark:text-red-300">
                            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                            OTP Verified Delivery on{' '}
                            {new Date(ord.delivery_otp_verified_at).toLocaleDateString('en-IN')}
                          </p>
                        )}
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => void handleBuyAgain(ord.order_number)}
                          className="btn-secondary px-3 py-1.5 text-xs"
                        >
                          <ShoppingBag className="h-3.5 w-3.5" aria-hidden="true" />
                          Buy Again
                        </button>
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

            {tab === 'notifications' && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 className="text-2xl font-bold">Order &amp; Delivery Notifications</h2>
                  {unreadNotifCount > 0 && (
                    <button
                      type="button"
                      onClick={() => void handleMarkNotificationsRead()}
                      disabled={notifBusy}
                      className="btn-outline px-3 py-1.5 text-xs"
                    >
                      Mark All Read
                    </button>
                  )}
                </div>
                {notifications.length === 0 ? (
                  <div className="card-surface p-8 text-center text-sm text-[var(--text-muted)]">
                    No notifications yet. Order confirmation, delivery dates, and shipping stage
                    updates will appear here.
                  </div>
                ) : (
                  <div className="space-y-3">
                    {notifications.map((n) => (
                      <div
                        key={n.id}
                        className={`card-surface p-4 text-sm ${
                          !n.is_read ? 'border-[var(--brand-primary)] bg-[var(--accent-pastel)]/35' : ''
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <p className="font-semibold">{n.title}</p>
                          <span className="text-[11px] text-[var(--text-muted)]">
                            {new Date(n.created_at).toLocaleString('en-IN')}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-[var(--text-muted)]">{n.message}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {tab === 'wishlist' && (
              <div className="space-y-4">
                <h2 className="text-2xl font-bold">Saved Wishlist</h2>
                {wishlist.length === 0 ? (
                  <div className="card-surface p-8 text-center">
                    <p className="text-sm text-[var(--text-muted)]">
                      Your wishlist is empty. Tap the heart icon on any soap to save it for later.
                    </p>
                    <Link to="/shop" className="btn-primary mt-4">
                      Explore Soaps
                    </Link>
                  </div>
                ) : (
                  <div className="grid gap-4 sm:grid-cols-2">
                    {wishlist.map(({ product }) => {
                      const effPrice = product.effective_price_inr || product.price_inr;
                      return (
                        <div key={product.id} className="card-surface flex gap-4 p-4">
                          <Link
                            to={`/products/${product.slug}`}
                            className="h-20 w-20 shrink-0 overflow-hidden rounded-lg bg-[var(--bg-subtle)]"
                          >
                            {product.primary_image && (
                              <img
                                src={product.primary_image}
                                alt={product.name}
                                className="h-full w-full object-cover"
                              />
                            )}
                          </Link>
                          <div className="flex flex-1 flex-col justify-between text-sm">
                            <div>
                              <Link
                                to={`/products/${product.slug}`}
                                className="font-serif font-bold hover:text-[var(--brand-primary)]"
                              >
                                {product.name}
                              </Link>
                              <p className="mt-0.5 text-xs font-semibold text-[var(--brand-primary)]">
                                {formatInr(effPrice)}
                                {product.discount_percent &&
                                  Number.parseFloat(product.discount_percent) > 0 && (
                                    <span className="ml-1.5 text-[11px] font-normal text-[var(--text-muted)] line-through">
                                      {formatInr(product.price_inr)}
                                    </span>
                                  )}
                              </p>
                            </div>
                            <div className="mt-2 flex items-center gap-2">
                              <button
                                type="button"
                                disabled={product.stock_status === 'out_of_stock'}
                                onClick={() => void addToCart(product, 1)}
                                className="btn-primary px-3 py-1 text-xs"
                              >
                                <ShoppingBag className="h-3.5 w-3.5" />
                                Add to Cart
                              </button>
                              <button
                                type="button"
                                aria-label="Remove from wishlist"
                                onClick={() => void handleRemoveWishlist(product.id)}
                                className="rounded p-1.5 text-[var(--status-danger)] hover:bg-red-50"
                              >
                                <Trash2 className="h-4 w-4" />
                              </button>
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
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
                    <label htmlFor="prof-username" className="block text-xs font-semibold">
                      Username (Optional — can be used to log in)
                    </label>
                    <input
                      id="prof-username"
                      type="text"
                      maxLength={60}
                      placeholder="e.g. priya_k"
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      className="input-field mt-1"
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
                    <div className="sm:col-span-2">
                      <AddressLocationVerifier
                        compact
                        heading="Verify & Confirm Delivery Location on Map"
                        address={{
                          address_line1: line1,
                          address_line2: line2,
                          city,
                          state: stateName,
                          postal_code: postalCode,
                        }}
                        onVerifiedChange={handleAddrLocationChange}
                        onApplyMapAddress={(patch) => {
                          if (patch.postal_code) setPostalCode(patch.postal_code);
                          if (patch.city) setCity(patch.city);
                          if (patch.address_line1) setLine1(patch.address_line1);
                        }}
                      />
                    </div>
                    <div className="sm:col-span-2 flex flex-wrap items-center gap-2">
                      <button
                        type="submit"
                        disabled={addrBusy || !addrLocationConfirmed}
                        className="btn-primary disabled:cursor-not-allowed disabled:opacity-60"
                      >
                        Save Address
                      </button>
                      <button
                        type="button"
                        onClick={() => setShowAddrForm(false)}
                        className="btn-secondary"
                      >
                        Cancel
                      </button>
                      {!addrLocationConfirmed && (
                        <span className="text-[11px] text-[var(--text-muted)]">
                          Verify &amp; confirm location on the map above to save.
                        </span>
                      )}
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

            {tab === 'payments' && (
              <div className="card-surface max-w-xl p-6">
                <h2 className="text-2xl font-bold">Saved Payment Preferences</h2>
                <p className="mt-1 text-xs text-[var(--text-muted)]">
                  Pre-select Cash on Delivery or UPI Transfer at checkout. We never collect or
                  store credit/debit card numbers, CVV, or banking passwords.
                </p>
                <form onSubmit={handleSavePaymentPref} className="mt-5 space-y-4">
                  <div className="space-y-2.5 text-sm">
                    <label className="flex cursor-pointer items-center gap-3 rounded-xl border border-[var(--border-subtle)] p-3.5">
                      <input
                        type="radio"
                        name="pref_method"
                        checked={preferredMethod === 'cod'}
                        onChange={() => setPreferredMethod('cod')}
                      />
                      <div>
                        <p className="font-semibold">Cash on Delivery (COD)</p>
                        <p className="text-xs text-[var(--text-muted)]">
                          Pay with cash or UPI upon delivery.
                        </p>
                      </div>
                    </label>
                    <label className="flex cursor-pointer items-center gap-3 rounded-xl border border-[var(--border-subtle)] p-3.5">
                      <input
                        type="radio"
                        name="pref_method"
                        checked={preferredMethod === 'upi_manual'}
                        onChange={() => setPreferredMethod('upi_manual')}
                      />
                      <div>
                        <p className="font-semibold">Direct UPI Transfer</p>
                        <p className="text-xs text-[var(--text-muted)]">
                          Save your UPI ID (VPA) for faster checkout verification.
                        </p>
                      </div>
                    </label>
                  </div>
                  <div>
                    <label htmlFor="pref-upi" className="block text-xs font-semibold">
                      Your UPI ID / VPA (Optional)
                    </label>
                    <input
                      id="pref-upi"
                      type="text"
                      maxLength={80}
                      placeholder="yourname@okaxis or mobile@ybl"
                      value={savedUpiVpa}
                      onChange={(e) => setSavedUpiVpa(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <button type="submit" disabled={prefBusy} className="btn-primary">
                    {prefBusy ? 'Saving...' : 'Save Payment Preference'}
                  </button>
                </form>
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
