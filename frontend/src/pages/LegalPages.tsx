import { SEOHead } from '../components/SEOHead';
import { useStoreInfo } from '../context/StoreContext';

export function TermsPage() {
  const { storeInfo } = useStoreInfo();
  return (
    <>
      <SEOHead
        title="Terms and Conditions"
        description="Terms and conditions for ordering handmade products from Karnatik Organics."
        canonicalPath="/terms"
      />
      <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold">Terms &amp; Conditions</h1>
        <div className="mt-6 space-y-4 text-sm leading-relaxed text-[var(--text-muted)]">
          <p>
            Welcome to {storeInfo.business_name}. By creating an account or placing an order on this
            storefront, you agree to provide accurate contact, delivery address, and PIN details.
          </p>
          <p>
            <strong>Pricing &amp; Orders:</strong> All product prices are displayed in Indian Rupees
            (INR) and verified strictly on our server at checkout. Duplicate order submissions are
            guarded via idempotency keys, and an order is confirmed only after server-side review.
          </p>
          <p>
            <strong>Delivery Verification (OTP):</strong> When a delivery person is assigned, a
            6-digit Delivery OTP is generated automatically in your account dashboard. Share this
            OTP only at the doorstep when receiving your parcel.
          </p>
          <p>
            <strong>Offers &amp; Lucky Spin Wheel:</strong> Promotional offers, seasonal themes, and
            optional spin-wheel rewards are controlled by the store owner, subject to availability
            and expiry. Spin-wheel results are determined exclusively on our server and cannot be
            transferred or exchanged for cash.
          </p>
          <p>
            <strong>Cancellations &amp; Product Use:</strong> Self-cancellation is permitted within
            24 hours while an order is in <em>Order Placed</em> or <em>Order Confirmed</em> status
            before packing starts. All soaps, lip balms, and personal-care items are external-use
            cosmetic products — review ingredients for personal allergies and patch-test before use.
          </p>
          <p>
            <strong>Account Security:</strong> Keep your login password private. We reserve the
            right to suspend accounts engaged in fraudulent orders, automated abuse, or attempts to
            bypass security controls.
          </p>
          <p className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/50 p-3 text-xs">
            Questions? Contact {storeInfo.business_name} at{' '}
            {storeInfo.business_email || 'our Contact page'}
            {storeInfo.business_phone ? ` or ${storeInfo.business_phone}` : ''}.{' '}
            <em>Business owner note: review final jurisdiction/GST clauses with a local legal advisor before public launch.</em>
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
        description="Privacy policy describing how Karnatik Organics secures and uses customer data."
        canonicalPath="/privacy"
      />
      <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold">Privacy Policy</h1>
        <div className="mt-6 space-y-4 text-sm leading-relaxed text-[var(--text-muted)]">
          <p>
            {storeInfo.business_name} collects only the information needed to fulfill your orders
            and support your account: your name, email address, mobile number, delivery addresses,
            optional delivery location verification, order history, and customer inquiries.
          </p>
          <p>
            <strong>Security &amp; Encryption:</strong> Passwords are hashed using Argon2id,
            authentication/CSRF tokens use cryptographic digests, and sensitive personal fields are
            stored with keyed HMAC-SHA512 blind indexes and Fernet encryption at rest. We never
            collect or store credit/debit card numbers, CVV codes, or banking passwords.
          </p>
          <p>
            <strong>Cookies &amp; Local Preferences:</strong> Essential HTTP-only cookies maintain
            your secure login session and CSRF protection. Local browser storage is used only for
            non-sensitive UI preferences such as dark/light theme, cookie-notice dismissal, and
            turning seasonal festival effects on or off.
          </p>
          <p>
            <strong>Data Sharing &amp; Retention:</strong> Your contact and order details are never
            sold to advertisers or data brokers. Data is stored strictly on our business server
            database to process orders, provide delivery updates, and send optional reorder
            reminders you consent to receive.
          </p>
          <p>
            <strong>Your Rights:</strong> You may view and update your profile and addresses in{' '}
            <em>My Account</em>, or contact us to request correction or deletion of your account
            data (subject to completed-order accounting retention rules).
          </p>
          <p className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/50 p-3 text-xs">
            Privacy contact: {storeInfo.business_email || 'our Contact page'}
            {storeInfo.business_address ? ` · ${storeInfo.business_address}` : ''}.{' '}
            <em>Business owner note: review DPDP Act 2023 / local privacy notice requirements with a legal advisor before launch.</em>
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
