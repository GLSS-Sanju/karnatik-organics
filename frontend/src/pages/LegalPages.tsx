import { SEOHead } from '../components/SEOHead';
import { useStoreInfo } from '../context/StoreContext';

export function TermsPage() {
  const { storeInfo } = useStoreInfo();
  return (
    <>
      <SEOHead
        title="Terms and Conditions"
        description="Terms and conditions for ordering handmade soaps from Karnatik Organics."
        canonicalPath="/terms"
      />
      <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold">Terms &amp; Conditions</h1>
        <div className="mt-6 space-y-4 text-sm leading-relaxed text-[var(--text-muted)]">
          <p>
            Welcome to {storeInfo.business_name}. By creating an account or placing an order on this
            self-hosted platform, you agree to provide accurate delivery and contact details.
          </p>
          <p>
            All product prices are displayed in Indian Rupees (INR) and verified on our server at
            checkout. Orders may be cancelled by customers while in Order Placed or Order Confirmed
            status before packing begins.
          </p>
          <p>
            Products are cosmetic bathing bars. Always inspect listed ingredients for personal
            allergies before use.
          </p>
        </div>
      </div>
    </>
  );
}

export function PrivacyPage() {
  const { storeInfo } = useStoreInfo();
  return (
    <>
      <SEOHead
        title="Privacy Policy"
        description="Privacy policy describing how Karnatik Organics stores customer account and order data locally."
        canonicalPath="/privacy"
      />
      <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold">Privacy Policy</h1>
        <div className="mt-6 space-y-4 text-sm leading-relaxed text-[var(--text-muted)]">
          <p>
            {storeInfo.business_name} stores your name, email, mobile number, delivery addresses,
            and order history strictly on our local business server database for order fulfillment
            and account management.
          </p>
          <p>
            Passwords are hashed using HMAC-SHA512 + Argon2id, and login/mobile identifiers are stored
            with keyed HMAC-SHA512 blind indexes and Fernet encryption at rest. We never collect or
            store credit/debit card numbers, CVV codes, or banking passwords.
          </p>
        </div>
      </div>
    </>
  );
}

export function RefundPolicyPage() {
  const { storeInfo } = useStoreInfo();
  return (
    <>
      <SEOHead
        title="Refund & Cancellation Policy"
        description="24-hour cancellation window, damaged shipment replacement, and refund rules for Karnatik Organics."
        canonicalPath="/refund-policy"
      />
      <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold">Refund &amp; Cancellation Policy</h1>
        <div className="mt-6 space-y-4 text-sm leading-relaxed text-[var(--text-muted)]">
          <p>
            <strong>24-Hour Self-Cancellation Window:</strong> Customers may cancel an order within{' '}
            <strong>24 hours</strong> of placement as long as the order status is still{' '}
            <em>Order Placed</em> or <em>Order Confirmed</em> (before packing begins). Once 24 hours
            elapse or packing starts, self-cancellation is locked in your account dashboard.
          </p>
          <p>
            <strong>Damaged or Wrong Items:</strong> Because handmade soaps are hygienic personal-care
            bars, opened/used bars cannot be returned. However, if you receive a damaged bar or wrong
            item, contact {storeInfo.business_name} within 48 hours of delivery with your order number
            and unboxing photo on {storeInfo.business_email || 'our Contact page'} or{' '}
            {storeInfo.business_phone} for an immediate replacement or verified UPI refund.
          </p>
          <p>
            <strong>Refund Processing:</strong> Verified prepaid UPI refunds are settled back to the
            source VPA within 5–7 business days and reflected in your My Account order status.
          </p>
        </div>
      </div>
    </>
  );
}
