import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ShieldCheck } from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { SEOHead } from '../components/SEOHead';
import { useCustomerAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { useStoreInfo } from '../context/StoreContext';
import { useToast } from '../context/ToastContext';
import type { Address, OrderDetail } from '../types';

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

  const [paymentMethod, setPaymentMethod] = useState<'cod' | 'upi_manual'>('cod');
  const [upiRef, setUpiRef] = useState('');
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!authLoading && !customer) {
      navigate('/login?next=/checkout');
    }
  }, [authLoading, customer, navigate]);

  useEffect(() => {
    if (!customer) return;
    setRecipientName(customer.full_name);
    setMobile(customer.mobile_number);
    apiFetch<Address[]>('/api/v1/account/addresses')
      .then((rows) => {
        setAddresses(rows);
        const def = rows.find((a) => a.is_default) || rows[0];
        if (def) setSelectedAddressId(def.id);
      })
      .catch(() => setAddresses([]));
  }, [customer]);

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
            };

      const order = await apiFetch<OrderDetail>('/api/v1/checkout', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      await refreshCart();
      showToast(`Order ${order.order_number} placed!`, 'success');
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

            {/* Payment Method */}
            <section className="card-surface p-6">
              <h2 className="text-xl font-bold">2. Payment Method</h2>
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
                        Pay {formatInr(cart.total_inr)} to UPI ID{' '}
                        <strong className="text-[var(--text-primary)]">{storeInfo.upi_vpa}</strong>{' '}
                        ({storeInfo.upi_payee_name}), then enter your UTR/reference below for
                        verification.
                      </p>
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
            <dl className="mt-4 space-y-2 border-t border-[var(--border-subtle)] pt-4 text-sm">
              <div className="flex justify-between">
                <dt className="text-[var(--text-muted)]">Subtotal</dt>
                <dd>{formatInr(cart.subtotal_inr)}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[var(--text-muted)]">Shipping</dt>
                <dd>
                  {Number.parseFloat(cart.shipping_charge_inr) === 0
                    ? 'Free'
                    : formatInr(cart.shipping_charge_inr)}
                </dd>
              </div>
              <div className="flex justify-between text-base font-bold">
                <dt>Grand Total</dt>
                <dd className="text-[var(--brand-primary)]">{formatInr(cart.total_inr)}</dd>
              </div>
            </dl>
            <button type="submit" disabled={submitting} className="btn-primary mt-6 w-full py-3">
              {submitting ? 'Placing Order...' : 'Place Order'}
            </button>
          </div>
        </form>
      </div>
    </>
  );
}
