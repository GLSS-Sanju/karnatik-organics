import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  Clock,
  ShieldCheck,
  Tag,
} from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import {
  AddressLocationVerifier,
  type LocationVerificationState,
} from '../components/AddressLocationVerifier';
import { SEOHead } from '../components/SEOHead';
import { useCustomerAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { useStoreInfo } from '../context/StoreContext';
import { useToast } from '../context/ToastContext';
import type {
  Address,
  CouponValidationResult,
  CustomerPaymentPref,
  LocationVerifyResult,
  OrderDetail,
  ReservationHold,
} from '../types';

export function CheckoutPage() {
  const { customer, loading: authLoading } = useCustomerAuth();
  const { cart, refreshCart } = useCart();
  const { storeInfo } = useStoreInfo();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [addresses, setAddresses] = useState<Address[]>([]);
  const [selectedAddressId, setSelectedAddressId] = useState<string>('new');
  const [recipientName, setRecipientName] = useState('');
  const [mobile, setMobile] = useState('');
  const [line1, setLine1] = useState('');
  const [line2, setLine2] = useState('');
  const [landmark, setLandmark] = useState('');
  const [city, setCity] = useState('');
  const [stateName, setStateName] = useState('Karnataka');
  const [postalCode, setPostalCode] = useState('');
  const [saveAddress, setSaveAddress] = useState(true);

  const [paymentMethod, setPaymentMethod] = useState<'cod' | 'upi_manual' | 'gateway'>('cod');
  const [upiRef, setUpiRef] = useState('');
  const [savedUpiVpa, setSavedUpiVpa] = useState<string | null>(null);
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  // 10-15 min low-stock reservation hold
  const [hold, setHold] = useState<ReservationHold | null>(null);
  const [holdRemainingSec, setHoldRemainingSec] = useState<number | null>(null);
  const [holdBlocked, setHoldBlocked] = useState(false);
  const [holdMessage, setHoldMessage] = useState('');
  const [reserving, setReserving] = useState(false);

  // Delivery GPS / Map / Address match verification
  const [gpsLat, setGpsLat] = useState<number | null>(null);
  const [gpsLng, setGpsLng] = useState<number | null>(null);
  const [gpsVerified, setGpsVerified] = useState(false);
  const [locationResult, setLocationResult] = useState<LocationVerifyResult | null>(null);
  const [locationConfirmed, setLocationConfirmed] = useState(false);

  const handleLocationStateChange = useCallback((state: LocationVerificationState) => {
    setGpsLat(state.gpsLat);
    setGpsLng(state.gpsLng);
    setGpsVerified(state.gpsVerified);
    setLocationResult(state.result);
    setLocationConfirmed(state.confirmed);
  }, []);

  // Coupon state
  const [couponInput, setCouponInput] = useState('');
  const [couponApplying, setCouponApplying] = useState(false);
  const [appliedCoupon, setAppliedCoupon] = useState<CouponValidationResult | null>(null);
  const [couponError, setCouponError] = useState('');

  useEffect(() => {
    if (!authLoading && !customer) {
      navigate('/login?next=/checkout');
    }
  }, [authLoading, customer, navigate]);

  const reserveStock = useCallback(async () => {
    if (!customer || cart.items.length === 0) return;
    setReserving(true);
    try {
      const res = await apiFetch<ReservationHold>('/api/v1/checkout/reserve', {
        method: 'POST',
      });
      if (res && typeof res === 'object' && res.expires_at) {
        setHold(res);
        setHoldBlocked(false);
        setHoldMessage('');
      }
    } catch (err) {
      setHold(null);
      setHoldRemainingSec(null);
      setHoldBlocked(true);
      setHoldMessage(
        err instanceof Error
          ? err.message
          : 'Another shopper currently holds a checkout reservation on limited stock.'
      );
    } finally {
      setReserving(false);
    }
  }, [customer, cart.items.length]);

  useEffect(() => {
    if (!customer) return;
    setRecipientName(customer.full_name);
    setMobile(customer.mobile_number);
    apiFetch<Address[]>('/api/v1/account/addresses')
      .then((rows) => {
        const list = Array.isArray(rows) ? rows : [];
        setAddresses(list);
        const def = list.find((a) => a.is_default) || list[0];
        if (def) setSelectedAddressId(def.id);
      })
      .catch(() => setAddresses([]));

    apiFetch<CustomerPaymentPref>('/api/v1/account/payment-preference')
      .then((pref) => {
        if (!pref || typeof pref !== 'object') return;
        if (
          pref.preferred_method === 'upi_manual' &&
          storeInfo.upi_manual_enabled &&
          storeInfo.upi_vpa
        ) {
          setPaymentMethod('upi_manual');
        } else if (pref.preferred_method === 'cod' && storeInfo.cod_enabled) {
          setPaymentMethod('cod');
        }
        if (pref.saved_upi_vpa) setSavedUpiVpa(pref.saved_upi_vpa);
      })
      .catch(() => {});
  }, [customer, storeInfo.cod_enabled, storeInfo.upi_manual_enabled, storeInfo.upi_vpa]);

  useEffect(() => {
    if (customer && cart.items.length > 0) {
      void reserveStock();
    }
  }, [customer, cart.items.length, reserveStock]);

  useEffect(() => {
    if (!hold?.expires_at) {
      setHoldRemainingSec(null);
      return;
    }
    const updateTimer = () => {
      const diff = Math.max(0, Math.floor((new Date(hold.expires_at).getTime() - Date.now()) / 1000));
      setHoldRemainingSec(diff);
    };
    updateTimer();
    const timerId = window.setInterval(updateTimer, 1000);
    return () => window.clearInterval(timerId);
  }, [hold]);

  const activeDeliveryAddress = (() => {
    const selectedAddr = addresses.find((a) => a.id === selectedAddressId);
    if (selectedAddressId !== 'new' && selectedAddr) {
      return {
        address_line1: selectedAddr.address_line1,
        address_line2: selectedAddr.address_line2,
        landmark: selectedAddr.landmark,
        city: selectedAddr.city,
        state: selectedAddr.state,
        postal_code: selectedAddr.postal_code,
      };
    }
    return {
      address_line1: line1,
      address_line2: line2,
      landmark,
      city,
      state: stateName,
      postal_code: postalCode,
    };
  })();

  const handleApplyCoupon = async () => {
    const code = couponInput.trim().toUpperCase();
    if (!code) {
      setCouponError('Please enter a coupon code.');
      return;
    }
    setCouponApplying(true);
    setCouponError('');
    try {
      const res = await apiFetch<CouponValidationResult>('/api/v1/checkout/apply-coupon', {
        method: 'POST',
        body: JSON.stringify({ code }),
      });
      setAppliedCoupon(res);
      setCouponInput(res.code);
      showToast(
        `Coupon ${res.code} applied: ${res.applied_percent}% off (${formatInr(res.discount_inr)} saved)!`,
        'success'
      );
    } catch (err) {
      setAppliedCoupon(null);
      setCouponError(err instanceof Error ? err.message : 'Unable to apply coupon code.');
    } finally {
      setCouponApplying(false);
    }
  };

  if (!customer) return null;

  if (cart.items.length === 0) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-16 text-center">
        <h1 className="text-3xl font-bold">Checkout</h1>
        <p className="mt-3 text-sm text-[var(--text-muted)]">Your shopping cart is empty.</p>
        <Link to="/shop" className="btn-primary mt-6">
          Browse Soaps
        </Link>
      </div>
    );
  }

  const handlePlaceOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!locationResult?.serviceable || !locationConfirmed) {
      setError(
        'Please verify your delivery address on the map and confirm both locations are correct before placing your order.'
      );
      return;
    }
    setError('');
    setSubmitting(true);

    try {
      const payload =
        selectedAddressId !== 'new'
          ? {
              address_id: selectedAddressId,
              payment_method: paymentMethod,
              upi_reference_id: paymentMethod === 'upi_manual' ? upiRef.trim() || null : null,
              customer_notes: notes.trim() || null,
              coupon_code: appliedCoupon?.code ?? null,
              gps_latitude: gpsLat !== null ? String(gpsLat) : null,
              gps_longitude: gpsLng !== null ? String(gpsLng) : null,
              gps_verified: gpsVerified,
            }
          : {
              new_address: {
                recipient_name: recipientName.trim(),
                mobile_number: mobile.trim(),
                address_line1: line1.trim(),
                address_line2: line2.trim() || null,
                landmark: landmark.trim() || null,
                city: city.trim(),
                state: stateName.trim(),
                postal_code: postalCode.trim(),
                is_default: addresses.length === 0,
              },
              save_new_address: saveAddress,
              payment_method: paymentMethod,
              upi_reference_id: paymentMethod === 'upi_manual' ? upiRef.trim() || null : null,
              customer_notes: notes.trim() || null,
              coupon_code: appliedCoupon?.code ?? null,
              gps_latitude: gpsLat !== null ? String(gpsLat) : null,
              gps_longitude: gpsLng !== null ? String(gpsLng) : null,
              gps_verified: gpsVerified,
            };

      const idemKey =
        typeof window !== 'undefined' && window.sessionStorage
          ? window.sessionStorage.getItem('ko_checkout_idem_key') ||
            (() => {
              const k =
                typeof crypto !== 'undefined' && crypto.randomUUID
                  ? crypto.randomUUID()
                  : `ko_${Date.now()}_${Math.random().toString(36).slice(2, 12)}`;
              window.sessionStorage.setItem('ko_checkout_idem_key', k);
              return k;
            })()
          : `ko_${Date.now()}`;

      const order = await apiFetch<OrderDetail>('/api/v1/checkout', {
        method: 'POST',
        headers: { 'X-Idempotency-Key': idemKey },
        body: JSON.stringify(payload),
      });
      if (paymentMethod === 'gateway') {
        try {
          const rzpOrder = await apiFetch<{
            order_number: string;
            razorpay_order_id: string;
            mock_mode: boolean;
          }>('/api/v1/payments/razorpay/create-order', {
            method: 'POST',
            body: JSON.stringify({ order_number: order.order_number }),
          });
          if (rzpOrder.mock_mode) {
            const mockSig = await apiFetch<{
              razorpay_order_id: string;
              razorpay_payment_id: string;
              razorpay_signature: string;
            }>('/api/v1/payments/razorpay/mock-signature', {
              method: 'POST',
              body: JSON.stringify({ order_number: order.order_number }),
            });
            await apiFetch('/api/v1/payments/razorpay/verify', {
              method: 'POST',
              body: JSON.stringify({
                order_number: order.order_number,
                ...mockSig,
              }),
            });
          } else {
            showToast(
              `Order ${order.order_number} created. Complete online payment when Razorpay Checkout opens.`,
              'info',
            );
          }
        } catch (payErr) {
          showToast(
            payErr instanceof Error
              ? payErr.message
              : 'Online payment is currently unavailable. Please choose COD or UPI.',
            'error',
          );
          navigate(`/order-confirmation/${order.order_number}`);
          return;
        }
      }
      try {
        window.sessionStorage.removeItem('ko_checkout_idem_key');
      } catch {
        // ignore storage cleanup errors
      }
      await refreshCart();
      showToast(
        paymentMethod === 'gateway'
          ? `Order ${order.order_number} placed & payment verified!`
          : `Order ${order.order_number} placed!`,
        'success',
      );
      navigate(`/order-confirmation/${order.order_number}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to place order.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <SEOHead
        title="Checkout"
        description="Complete your Karnatik Organics order with verified delivery details and payment selection."
        canonicalPath="/checkout"
        noIndex
      />

      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold">Secure Checkout</h1>
        <p className="mt-1 text-sm text-[var(--text-muted)]">
          Ordering as {customer.full_name} ({customer.email}) • {customer.mobile_number}
        </p>

        {holdBlocked ? (
          <div
            role="alert"
            className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950"
          >
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
              <div>
                <p className="font-semibold">Limited-Stock Checkout Lock Active</p>
                <p className="text-xs">{holdMessage}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => void reserveStock()}
              disabled={reserving}
              className="btn-outline px-3 py-1.5 text-xs"
            >
              {reserving ? 'Checking...' : 'Retry Stock Hold'}
            </button>
          </div>
        ) : hold && holdRemainingSec !== null ? (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--brand-primary)]/25 bg-[var(--accent-pastel)]/55 px-4 py-3 text-xs text-[var(--text-primary)]">
            <div className="flex items-center gap-2">
              <Clock className="h-4 w-4 text-[var(--brand-primary)]" />
              <span>
                {holdRemainingSec > 0 ? (
                  <>
                    <strong>{hold.hold_minutes}-Minute Exclusive Checkout Lock:</strong> Stock is
                    held for you for{' '}
                    <strong>
                      {Math.floor(holdRemainingSec / 60)}:
                      {String(holdRemainingSec % 60).padStart(2, '0')}
                    </strong>
                    .
                  </>
                ) : (
                  <strong>Your stock reservation window expired.</strong>
                )}
              </span>
            </div>
            {holdRemainingSec === 0 && (
              <button
                type="button"
                onClick={() => void reserveStock()}
                disabled={reserving}
                className="btn-primary px-3 py-1 text-xs"
              >
                Renew Hold
              </button>
            )}
          </div>
        ) : null}

        {error && (
          <div role="alert" className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-900">
            {error}
          </div>
        )}

        <form onSubmit={handlePlaceOrder} className="mt-8 grid gap-8 lg:grid-cols-3">
          <div className="space-y-6 lg:col-span-2">
            {/* Delivery Address */}
            <section className="card-surface p-6">
              <h2 className="text-xl font-bold">1. Delivery Address</h2>

              {addresses.length > 0 && (
                <div className="mt-4 space-y-2.5">
                  {addresses.map((addr) => (
                    <label
                      key={addr.id}
                      className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 text-sm ${
                        selectedAddressId === addr.id
                          ? 'border-[var(--brand-primary)] bg-[var(--accent-pastel)]/40'
                          : 'border-[var(--border-subtle)]'
                      }`}
                    >
                      <input
                        type="radio"
                        name="address_choice"
                        checked={selectedAddressId === addr.id}
                        onChange={() => setSelectedAddressId(addr.id)}
                        className="mt-1"
                      />
                      <div>
                        <p className="font-semibold">
                          {addr.recipient_name} • {addr.mobile_number}
                        </p>
                        <p className="text-[var(--text-muted)]">
                          {addr.address_line1}
                          {addr.address_line2 ? `, ${addr.address_line2}` : ''}, {addr.city},{' '}
                          {addr.state} — {addr.postal_code}
                        </p>
                      </div>
                    </label>
                  ))}

                  <label className="flex cursor-pointer items-center gap-2 pt-1 text-sm font-semibold text-[var(--brand-primary)]">
                    <input
                      type="radio"
                      name="address_choice"
                      checked={selectedAddressId === 'new'}
                      onChange={() => setSelectedAddressId('new')}
                    />
                    <span>Use a new delivery address</span>
                  </label>
                </div>
              )}

              {selectedAddressId === 'new' && (
                <div className="mt-4 grid gap-4 sm:grid-cols-2">
                  <div>
                    <label htmlFor="co-recipient" className="block text-xs font-semibold">
                      Recipient Name
                    </label>
                    <input
                      id="co-recipient"
                      type="text"
                      required
                      value={recipientName}
                      onChange={(e) => setRecipientName(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <div>
                    <label htmlFor="co-mobile" className="block text-xs font-semibold">
                      Delivery Mobile Number
                    </label>
                    <input
                      id="co-mobile"
                      type="tel"
                      required
                      value={mobile}
                      onChange={(e) => setMobile(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label htmlFor="co-line1" className="block text-xs font-semibold">
                      Address Line 1 (House / Flat / Street)
                    </label>
                    <input
                      id="co-line1"
                      type="text"
                      required
                      minLength={5}
                      value={line1}
                      onChange={(e) => setLine1(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <div>
                    <label htmlFor="co-line2" className="block text-xs font-semibold">
                      Address Line 2 (Area / Locality)
                    </label>
                    <input
                      id="co-line2"
                      type="text"
                      value={line2}
                      onChange={(e) => setLine2(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <div>
                    <label htmlFor="co-landmark" className="block text-xs font-semibold">
                      Landmark (Optional)
                    </label>
                    <input
                      id="co-landmark"
                      type="text"
                      value={landmark}
                      onChange={(e) => setLandmark(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <div>
                    <label htmlFor="co-city" className="block text-xs font-semibold">
                      City / Town
                    </label>
                    <input
                      id="co-city"
                      type="text"
                      required
                      value={city}
                      onChange={(e) => setCity(e.target.value)}
                      className="input-field mt-1"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label htmlFor="co-state" className="block text-xs font-semibold">
                        State
                      </label>
                      <input
                        id="co-state"
                        type="text"
                        required
                        value={stateName}
                        onChange={(e) => setStateName(e.target.value)}
                        className="input-field mt-1"
                      />
                    </div>
                    <div>
                      <label htmlFor="co-pin" className="block text-xs font-semibold">
                        PIN Code
                      </label>
                      <input
                        id="co-pin"
                        type="text"
                        required
                        pattern="[1-9][0-9]{5}"
                        value={postalCode}
                        onChange={(e) => setPostalCode(e.target.value)}
                        className="input-field mt-1"
                      />
                    </div>
                  </div>
                  <label className="flex items-center gap-2 text-xs text-[var(--text-muted)] sm:col-span-2">
                    <input
                      type="checkbox"
                      checked={saveAddress}
                      onChange={(e) => setSaveAddress(e.target.checked)}
                    />
                    <span>Save this address to my account</span>
                  </label>
                </div>
              )}
            </section>

            {/* GPS, Map & Address Similarity Verification */}
            <AddressLocationVerifier
              heading="2. Delivery Location, Map & GPS Confirmation"
              address={activeDeliveryAddress}
              onVerifiedChange={handleLocationStateChange}
              onApplyMapAddress={
                selectedAddressId === 'new'
                  ? (patch) => {
                      if (patch.postal_code) setPostalCode(patch.postal_code);
                      if (patch.city) setCity(patch.city);
                      if (patch.address_line1) setLine1(patch.address_line1);
                    }
                  : undefined
              }
            />

            {/* Payment Method */}
            <section className="card-surface p-6">
              <h2 className="text-xl font-bold">3. Payment Method</h2>
              <div className="mt-4 space-y-3">
                {storeInfo.cod_enabled && (
                  <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-[var(--border-subtle)] p-4 text-sm">
                    <input
                      type="radio"
                      name="payment_method"
                      checked={paymentMethod === 'cod'}
                      onChange={() => setPaymentMethod('cod')}
                      className="mt-1"
                    />
                    <div>
                      <p className="font-semibold">Cash on Delivery (COD)</p>
                      <p className="text-xs text-[var(--text-muted)]">
                        Pay in cash or UPI upon delivery of your handmade soaps.
                      </p>
                    </div>
                  </label>
                )}

                {storeInfo.upi_manual_enabled && storeInfo.upi_vpa && (
                  <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-[var(--border-subtle)] p-4 text-sm">
                    <input
                      type="radio"
                      name="payment_method"
                      checked={paymentMethod === 'upi_manual'}
                      onChange={() => setPaymentMethod('upi_manual')}
                      className="mt-1"
                    />
                    <div className="w-full">
                      <p className="font-semibold">Direct UPI Transfer</p>
                      <p className="text-xs text-[var(--text-muted)]">
                        Pay{' '}
                        {formatInr(appliedCoupon ? appliedCoupon.total_inr : cart.total_inr)} to UPI
                        ID <strong className="text-[var(--text-primary)]">{storeInfo.upi_vpa}</strong>{' '}
                        ({storeInfo.upi_payee_name}), then enter your UTR/reference below for
                        verification.
                      </p>
                      {savedUpiVpa && (
                        <p className="mt-1 text-[11px] text-[var(--brand-primary)]">
                          Saved preferred customer UPI ID: <strong>{savedUpiVpa}</strong>
                        </p>
                      )}
                      {paymentMethod === 'upi_manual' && (
                        <input
                          type="text"
                          placeholder="UPI Reference / UTR Number (optional at checkout)"
                          value={upiRef}
                          onChange={(e) => setUpiRef(e.target.value)}
                          className="input-field mt-2"
                        />
                      )}
                    </div>
                  </label>
                )}

                <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-[var(--border-subtle)] p-4 text-sm">
                  <input
                    type="radio"
                    name="payment_method"
                    checked={paymentMethod === 'gateway'}
                    onChange={() => setPaymentMethod('gateway')}
                    className="mt-1"
                  />
                  <div>
                    <p className="font-semibold">
                      Razorpay Online Payment (Cards / UPI / Netbanking)
                    </p>
                    <p className="text-xs text-[var(--text-muted)]">
                      Server-side HMAC-SHA256 verified checkout with duplicate-payment protection.
                      {!storeInfo.payment_gateway_enabled &&
                        ' Requires Razorpay keys configured on the server (mock payments are disabled by default).'}
                    </p>
                  </div>
                </label>
              </div>

              <div className="mt-4 space-y-2 text-xs text-[var(--text-muted)]">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 shrink-0 text-[var(--brand-primary)]" />
                  <span>
                    We never ask for or store debit/credit card numbers, CVV, or banking passwords.
                  </span>
                </div>
                {!storeInfo.payment_gateway_enabled && (
                  <p className="rounded-lg bg-[var(--bg-subtle)] px-3 py-2">
                    Online card gateway integration is optional and currently disabled. Configure
                    gateway settings in Admin Settings and backend environment variables when ready
                    to accept online gateway payments.
                  </p>
                )}
              </div>

              <div className="mt-4">
                <label htmlFor="co-notes" className="block text-xs font-semibold">
                  Order Delivery Notes (Optional)
                </label>
                <input
                  id="co-notes"
                  type="text"
                  maxLength={500}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Call before delivery, gift note, etc."
                  className="input-field mt-1"
                />
              </div>
            </section>
          </div>

          {/* Summary */}
          <div className="card-surface h-fit p-6">
            <h2 className="text-xl font-bold">Order Summary</h2>
            <ul className="mt-4 divide-y divide-[var(--border-subtle)] text-sm">
              {cart.items.map((item) => (
                <li key={item.product_id} className="flex justify-between gap-3 py-2.5">
                  <span>
                    {item.name} × {item.quantity}
                  </span>
                  <span className="font-semibold">{formatInr(item.line_total_inr)}</span>
                </li>
              ))}
            </ul>

            {/* Festival & Lucky Offer Coupon Box */}
            <div className="mt-4 border-t border-[var(--border-subtle)] pt-4">
              <label htmlFor="co-coupon" className="flex items-center gap-1.5 text-xs font-semibold">
                <Tag className="h-3.5 w-3.5 text-[var(--brand-primary)]" />
                Have a Festival or Offer Coupon?
              </label>
              <div className="mt-2 flex gap-2">
                <input
                  id="co-coupon"
                  type="text"
                  value={couponInput}
                  onChange={(e) => setCouponInput(e.target.value.toUpperCase())}
                  placeholder="e.g. FESTIVAL27"
                  disabled={Boolean(appliedCoupon)}
                  className="input-field py-2 text-xs uppercase"
                />
                {appliedCoupon ? (
                  <button
                    type="button"
                    onClick={() => {
                      setAppliedCoupon(null);
                      setCouponInput('');
                      setCouponError('');
                    }}
                    className="btn-outline shrink-0 px-3 py-2 text-xs"
                  >
                    Remove
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => void handleApplyCoupon()}
                    disabled={couponApplying}
                    className="btn-outline shrink-0 px-3 py-2 text-xs"
                  >
                    {couponApplying ? 'Checking...' : 'Apply'}
                  </button>
                )}
              </div>
              {appliedCoupon && (
                <p className="mt-1.5 text-xs text-red-800">
                  <strong>{appliedCoupon.code}</strong> ({appliedCoupon.applied_percent}% off)
                  applied!
                  {appliedCoupon.slots_remaining !== null &&
                    ` ${appliedCoupon.slots_remaining} member slots left.`}
                </p>
              )}
              {couponError && (
                <p role="alert" className="mt-1.5 text-xs text-red-700">
                  {couponError}
                </p>
              )}
            </div>

            <dl className="mt-4 space-y-2 border-t border-[var(--border-subtle)] pt-4 text-sm">
              <div className="flex justify-between">
                <dt className="text-[var(--text-muted)]">Subtotal</dt>
                <dd>{formatInr(appliedCoupon ? appliedCoupon.subtotal_inr : cart.subtotal_inr)}</dd>
              </div>
              {appliedCoupon && Number.parseFloat(appliedCoupon.discount_inr) > 0 && (
                <div className="flex justify-between text-red-800">
                  <dt>Coupon Discount ({appliedCoupon.applied_percent}%)</dt>
                  <dd>-{formatInr(appliedCoupon.discount_inr)}</dd>
                </div>
              )}
              <div className="flex justify-between">
                <dt className="text-[var(--text-muted)]">Shipping</dt>
                <dd>
                  {Number.parseFloat(
                    appliedCoupon ? appliedCoupon.shipping_charge_inr : cart.shipping_charge_inr
                  ) === 0
                    ? 'Free'
                    : formatInr(
                        appliedCoupon ? appliedCoupon.shipping_charge_inr : cart.shipping_charge_inr
                      )}
                </dd>
              </div>
              {cart.gst_enabled && Number.parseFloat(cart.total_gst_inr || '0') > 0 && (
                <div className="space-y-1 rounded-lg bg-[var(--bg-subtle)] p-2.5 text-xs">
                  <div className="flex justify-between">
                    <dt className="text-[var(--text-muted)]">
                      Taxable Value ({cart.gst_price_mode === 'exclusive' ? 'GST Extra' : 'Incl. GST'})
                    </dt>
                    <dd>{formatInr(cart.taxable_value_inr || '0.00')}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-[var(--text-muted)]">
                      {Number.parseFloat(cart.igst_inr || '0') > 0
                        ? 'Est. IGST'
                        : 'Est. CGST + SGST'}
                    </dt>
                    <dd>{formatInr(cart.total_gst_inr || '0.00')}</dd>
                  </div>
                </div>
              )}
              <div className="flex justify-between text-base font-bold">
                <dt>Grand Total</dt>
                <dd className="text-[var(--brand-primary)]">
                  {formatInr(appliedCoupon ? appliedCoupon.total_inr : cart.total_inr)}
                </dd>
              </div>
            </dl>
            <button
              type="submit"
              disabled={
                submitting ||
                holdBlocked ||
                holdRemainingSec === 0 ||
                !locationResult?.serviceable ||
                !locationConfirmed
              }
              className="btn-primary mt-6 w-full py-3 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {submitting ? 'Placing Order...' : 'Place Order'}
            </button>
            {(!locationResult?.serviceable || !locationConfirmed) && !holdBlocked && (
              <p className="mt-2 text-center text-[11px] text-[var(--text-muted)]">
                Verify your address on the map and tick Confirm Both Locations above to enable Place
                Order.
              </p>
            )}
          </div>
        </form>
      </div>
    </>
  );
}
