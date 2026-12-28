# UI/UX Design Specification — Karnatik Organics

**Document Version:** 2.0  
**Date:** 2026-12-27

---

## 1. Brand & Visual Direction

**Aesthetic Tone:** Botanical, grounded, calm, handcrafted, trustworthy (`Feel the real. Be the real.`).  
> **Visual Assets & Photography:** Uses verified Karnatik Organic Cosmetics soap packaging photography (`/images/products/*.jpg`/`.png` with `.webp` `<picture>` sources), sunlit botanical hero & craft scenes (`/images/brand/*.webp`), and `og-preview.jpg` (`1200×630`). Decorative overlaid SVG botanical ornaments were removed for clean product photography. Initial product records carry `is_placeholder_data` only where prices/formulations await business confirmation via `/admin/products`.

### 1.1 Color Palette (Light & Dark Modes from `tokens.css`)

| Token | Light Mode Hex | Dark Mode Hex | Usage |
|---|---|---|---|
| `--bg-primary` | `#F8F5EB` (Cream) | `#191111` (Deep Charcoal Red) | Main page background |
| `--bg-surface` | `#FFFDF6` (Ivory) | `#231717` (Dark Mahogany) | Cards, modals, checkout summary |
| `--bg-subtle` | `#EDE8D7` (Natural Sand) | `#2D1D1D` (Muted Burgundy) | Highlight sections, why-choose strip |
| `--brand-primary` | `#9C2220` (Dark Red) | `#E06C6A` (Soft Coral Red) | Primary CTAs, active nav, headings accent |
| `--brand-hover` | `#7E1B19` (Deep Red) | `#EA8583` | Button hover states |
| `--accent-sage` | `#E2B9B8` (Muted Rose) | `#6E4342` | Botanical sprigs, dividers |
| `--accent-gold` | `#C6A65B` (Muted Gold) | `#D4B46A` | Rings, stars, call pill borders |
| `--accent-earth` | `#8F6538` (Warm Earth) | `#CE9972` | Secondary category labels |
| `--accent-pastel` | `#F8E6E6` (Soft Rose Pastel) | `#3A1E1E` | Trust badges, callout panels |
| `--text-primary` | `#261313` (Deep Espresso) | `#F5F2E8` (Soft Cream) | Body copy, headings |
| `--text-muted` | `#685151` | `#C4B0B0` | Subtitles, metadata, weights |
| `--border-subtle` | `#DDD6C3` | `#422828` | Card borders, table dividers |
| `--status-success` | `#7E1B19` | `#D95C59` | In stock, delivered, success toasts |
| `--status-warning` | `#B76E1D` | `#E09F3E` | Low stock, pending verification |
| `--status-danger` | `#A63434` | `#E06C6C` | Out of stock, errors, cancellation |

### 1.2 Typography & Scale
- **Display / Headings Font:** `'Cormorant Garamond'` or `'Playfair Display'` (with clean serif fallback `Georgia, serif`, bundled locally via `@fontsource` or clean system/self-hosted font files so zero external CDN dependency is required on offline/LAN servers!).
- **Body / UI Font:** `'Inter'` or `'Plus Jakarta Sans'` (bundled locally via `@fontsource` + `system-ui, sans-serif` fallback).
- **Scale:** `h1` (`clamp(2rem, 4vw, 3.25rem)`), `h2` (`1.875rem`), `h3` (`1.375rem`), body (`1rem` / 16px, line-height `1.65`).

---

## 2. Storefront Page Inventory & Structure (19 Storefront Routes)

### Navigation Chrome
- **Announcement Strip:** Forest-green slim banner displaying `"Discover the goodness of nature with our handmade organic soaps."` (configurable in Admin Promo Banner Settings) and a one-tap `Call Us: +91-7899898719` (`tel:`) badge gated on `storeInfo.business_phone`.
- **Sticky Header:** Brand logo (`Karnatik Organics` + `Feel the real. Be the real.`), Links (`Home`, `Shop`, `Ingredients`, `About`, `Contact`), Search Bar, Dark Mode Toggle (`Sun`/`Moon`), Cart Button with live badge count, Account Menu (`Login` / `Register` or `My Account` + `Logout`), Mobile Drawer menu (`< 768px` including one-tap `Call Us`).
- **Floating Quick Actions & Consent:** Fixed bottom-right `Call Us` button (opposite bottom-left `Back to top` button) and dismissible **Cookie & Privacy Consent Banner** (`CookieConsentBanner.tsx`) gating optional Google Maps / analytics preferences via `secureCache.ts`.
- **Footer:** Forest-green footer with brand mission, Quick Links (`Home`, `Shop`, `Ingredients`, `About`, `Contact`, `Sitemap`), Customer Support links (`My Account`, `Cart`, `Terms`, `Privacy`, `Refund Policy`), live Business Contact Info, conditional Newsletter subscription (`newsletter_enabled`), and dynamic Copyright year.

### Page Breakdown

1. **`/` — Home Page**
   - Dismissible **Getting Started** onboarding banner persisted via encrypted `secureCache.ts`.
   - **Auto-Changing Banner Slider** (`HeroBannerSlider`): full-width 1–10 scheduled slides using `<picture>` WebP desktop/mobile images, fade transition, arrows/dots/swipe/keyboard controls, pause on hover/touch + pause button, static single-banner mode, `prefers-reduced-motion` support.
   - **Scrolling Strip** (`ScrollingTicker`): pure-CSS seamless duplicated marquee supporting text, product links, offers, and click-to-copy coupon codes (auto-hidden when expired/inactive/exhausted), RTL/LTR direction, adjustable speed, pause on hover + play/pause toggle, static wrapped list for reduced motion.
   - Hero Banner: Split botanical hero (`Give Your Skin The Real Soap.`, `Shop Now` button, `Explore Ingredients` link, preloaded WebP collection banner + backlit botanical backdrop with visible dark-forest styling and readable gradient scrim in Dark Mode).
   - Featured Soaps Grid (5-column desktop / 2-column mobile grid with pastel stages, Wishlist toggles & discount badges), **Deals & Festival Offers** banner (`/api/v1/public/offers`), **Buy Again** shelf (`/api/v1/account/buy-again` when logged in), and Best-Selling Soaps section.
   - "Why Choose Karnatik Organics?" 5-pillar strip (`Cold-Pressed Oils`, `Small-Batch Control`, `Gentle Cleansing`, `Clean Formulation`, `Real Oils & Butters`).
   - "Pure Care, Naturally" Brand Story editorial split with botanical photography + **Customer Voices** card (showing approved DB reviews or explicit verification standard).
   - **Auto-Playing Video Row** (`VideoRow`): up to 5 muted looped inline videos on desktop (3 tablet, 1–2 mobile), auto-advancing loop with arrows & swipe, `IntersectionObserver` visibility gating, poster + `preload="metadata"`, tap/click modal player with sound & controls, optional product link.
   - Interactive FAQ Accordion with one-tap `Call Us` support CTA + Trust Strip & Quality Badges.

2. **`/shop` — Shop / Products Page**
   - Search bar (`search`), Category filter, Min/Max Price (INR) range filter, In-Stock Only checkbox, Price/Newest/Featured Sorting, and pagination (`page` / `page_size`).
   - Responsive product cards with `<picture>` `.webp` images (`loading="lazy"`), stock badge, weight, pastel botanical backing, **Add to Cart** & **Buy Now** actions.

3. **`/products/:slug` — Product Details Page**
   - Breadcrumb (`Home / Shop / Product Name` with BreadcrumbList schema).
   - Left column: Main product photo + clickable thumbnail strip.
   - Right column: Category pill, Product Name, Weight, INR Price, Stock badge & live available units, Short summary, Quantity stepper (`1..available_quantity`), **Add to Cart**, **Buy Now**.
   - Accordion / Tabbed verified details: Description, Verified Ingredients, Verified Benefits, Usage Instructions, Storage Instructions.
   - Customer Reviews section: Aggregate average rating + individual verified reviews + authenticated review submission form.

4. **`/about` — About Us**
   - Brand story, Karnataka roots, Mission & Vision cards, 4-step Handmade Soap Craft timeline, Brand Values grid.

5. **`/ingredients` — Ingredients & Benefits**
   - Overview of ingredient transparency policy.
   - Dynamic per-product ingredient cards pulled directly from live DB products (`Coconut Radiance`, `Lemon Fresh`, `Marine Green`, `French Rose`, `Lavender Meadow`, etc.).
   - Usage & Care best practices + Ingredient FAQ accordion.

6. **`/contact` — Contact Us**
   - Two-column layout: Left side displays configurable Business Address, Email, Phone, WhatsApp quick-chat button, Operating Hours. Right side hosts the Contact Form (`Name`, `Email`, `Phone`, `Subject`, `Message`) with live client + backend validation and toast feedback.
   - Optional Google Maps iframe rendered **only if** `google_maps_embed_url` is configured in Admin Settings.

7. **`/register` — Customer Registration**
   - Centered card form: Full Name, Email, Mobile Number, Password (with strength meter + rules checklist + show/hide toggle), Confirm Password, Terms & Conditions checkbox linking to `/terms` & `/privacy`, Submit button, link to `/login`.

8. **`/login` — Customer Login**
   - Email, Password (with show/hide toggle), Remember Me checkbox, Forgot Password link (`/forgot-password`), Login button, Create Account link (`/register`).

9. **`/forgot-password` & `/reset-password`**
   - Email input -> uniform non-enumerating confirmation message; `/reset-password?token=...` form for new password + confirm password.

10. **`/cart` — Shopping Cart**
    - Line items table/cards: Image, Name, Weight, Unit Price, Quantity stepper (debounced/validated against live stock), Line Total, Remove button (with confirmation if clearing cart).
    - Summary box: Subtotal, Shipping Fee (showing free-shipping progress indicator if threshold configured), Grand Total, **Proceed to Checkout** CTA.
    - Empty cart state with **Browse Soaps** link.

11. **`/checkout` — Checkout**
    - Live **10–15 Minute Stock Hold Countdown** banner (`POST /checkout/reserve`; displays retry hold prompt on `409` conflict while disabling submission).
    - Contact Info -> Saved Address Picker or New Address Form -> **Delivery Location & GPS Verification** (`Verify GPS Location` / `Verify PIN Only` via `POST /checkout/verify-location`) -> Payment Method Selection (`Cash on Delivery`, plus `Manual UPI` prefetched from saved customer payment preferences if enabled) -> **Festival / Lucky Coupon Input** (`POST /checkout/apply-coupon`) -> Order Summary -> Place Order button.
    - Note for UPI (when enabled): shows merchant UPI ID / amount and optional UTR field cleanly without ever asking for card numbers, CVV, or bank PINs.

12. **`/order-confirmation/:orderNumber` — Order Confirmation**
    - Success banner, Order Number, Order Date, Status badge, Customer & Shipping Address details, Itemized product table, Payment Method & Status, Print Receipt button (`@media print` stylesheet), links to **Track Order** and **Continue Shopping**.

13. **`/account` — Customer Dashboard**
    - Seven-tab sidebar layout:
      - **My Orders:** Order history cards with status badges, payment status, expected delivery date, dispatch stage/location, prominent **6-Digit Delivery OTP Card** (`customer_delivery_otp`) while awaiting delivery, `Cancel Locked` indicator, and View Details / Track Delivery actions.
      - **Notifications:** Order confirmation, delivery date, and dispatch location notifications + `Mark All Read`.
      - **Wishlist:** Saved favorite products with effective discounted prices, `Add to Cart`, and remove controls.
      - **Profile Details:** Edit permitted fields (Full Name, Mobile Number).
      - **Saved Addresses:** Add and delete delivery addresses.
      - **Payment Preferences:** Save preferred COD or Manual UPI VPA (never cards/CVV/bank logins).
      - **Change Password & Security:** Update password + Logout button.

14. **`/orders/:orderNumber/track` — Order Tracking**
    - 6-step milestone progress stepper (`Order Placed` → `Order Confirmed` → `Processing` → `Shipped` → `Out for Delivery` → `Delivered`), plus Delivery Date, Dispatch Stage (`Confirmed`, `Packing`, `Near Your Location`), Current Location card, `GPS Verified` badge, applied coupon summary, and `Cancelled` state banner if cancelled.
    - **Delivery OTP Verification & Print Summary:** Displays a dedicated Flipkart/Amazon-style **Doorstep Delivery Verification OTP** box while out for delivery or dispatched, `OTP Verified Delivery` confirmation once completed, and a clean print receipt trigger (`Print Summary`).
    - **Cancel Order** button when within the 24-hour window (`order_placed` or `order_confirmed`) triggering an accessible confirmation modal; transitions visibly to a disabled **`Cancel Locked`** button displaying the 24-hour lock reason rather than disappearing while awaiting delivery.

15. **Supporting Pages:** `/terms`, `/privacy`, `/refund-policy` (Refund & Cancellation Policy), and Custom `/404` page with quick navigation back to `/` and `/shop`.

---

## 3. Administrator Console UI (`/admin/*`)

Completely separate layout shell (`AdminLayout`) with dark/light theme support, fixed collapsible sidebar, top bar displaying admin name + role + live **Notification Bell** + **Desktop System Alert** integration + logout button, and strictly guarded routes:
- `/login`: Single unified login page accepting email **or username** for both customers and admins (no visible admin login link/tab; TOTP input appears only when required by the account). Legacy `/admin/login` redirects to `/login`.
- `/admin/dashboard`: 4 KPI cards + **Profit & Loss (P&L)** & **Super-Admin Soap Investment** strips + **Timed Top Storefront Offer Bar & Timer** controller (`coupons.manage`) + **Super-Admin Data Reset & Factory Wipe** panel (`data.reset`) + 14-Day Revenue Chart + **10–25 Day Two-Time CRM Follow-Up Queue** + Low-Stock Alert panel + Recent Orders table + live **Store Onboarding & Launch Checklist** + **Admin Credentials & Multi-Admin Team (`AdminAccessManager`)** across `5–6+` admin accounts.
- `/admin/customers`: Searchable table (ID, Name, Email, Mobile, Joined Date, Status badge, Order Count), Customer Order History modal, Activate/Suspend confirmation modal, and cryptographic storage notice. Zero password/token fields anywhere.
- `/admin/products`: Product table (with discount `%` and Super-Admin-restricted `cost_price_inr`) + Create/Edit Product Drawer/Modal + Category creation + Multi-Image Upload & Reorder manager + Customer Review Moderation panel.
- `/admin/banners`: Homepage Banner Slider management table, slide-over create/edit drawer (desktop + optional mobile image, scheduling), reorder, active toggle, live preview, and autoplay settings.
- `/admin/ticker`: Scrolling Strip management with type picker (`Text`, `Product`, `Offer`, `Coupon` linked to `/admin/coupons`), live status badge for expired/inactive coupons, reorder, scheduling, and direction/speed/separator settings.
- `/admin/videos`: Auto-Playing Video Row manager with video & poster upload, conversion status badges (`Uploading`/`Converting`/`Ready`/`Failed` + Retry button), product link, reorder, and visible-count/autoplay settings.
- `/admin/festivals`: Festival Themes manager with 24 pre-seeded Indian & seasonal presets plus custom theme creation, schedule date pickers, hex colour pickers, effect & corner-art selectors, snow-pile toggle, optional WebP backdrop upload, live mini preview, and admin-only on/off switch. *(No storefront top greeting banner or visitor `Effects On/Off` toggle — turning a theme ON automatically runs meaningful effects, including tricolor flag walls + 3-jet flypast with saffron/white/green smoke trails for Republic Day & Independence Day, fireworks for Deepavali, crystalline snow, gulal clouds for Holi, sky lanterns, and kites.)*
- `/admin/pages`: Elementor-style visual Page Builder supporting 9 structured section types, add/edit/reorder/duplicate/delete blocks, Save Draft, Live Preview modal, Publish/Unpublish, storefront menu toggle, and SEO title/description. Live pages render at `/p/<slug>`.
- `/admin/coupons`: Festival & offer promo code creator (`fixed` % or `lucky_range` 10%–15%), member limit tracking, single-use toggle, homepage promo flag, and expiry controls.
- `/admin/orders`: Filterable orders table + Order Detail Modal (items, address, GPS badge, coupon discount, payment verification, Razorpay refund / Shiprocket controls, **Confirm with Expected Delivery Date**, and granular **Tracking Stage / Location** updates). *(Doorstep Delivery Assignment & Auto OTP UI panel removed per owner request; backend OTP APIs remain available.)*
- `/admin/inventory`: Stock levels overview with Low-Stock / Out-of-Stock filter tabs + Stock Adjustment modal (positive/negative delta + reason) + Inventory Transaction ledger table.
- `/admin/reports`: Period toggle (Daily/Weekly/Monthly) + Product-wise & Best-Seller tables + CSV & Excel (`.xlsx`) downloads for **Sales**, **Orders**, and **Customers**.
- `/admin/audit-logs`: Searchable security & administrative audit trail viewer (`audit.read` permission).
- `/admin/settings`: Store Info, Shipping, Payment toggles, Low-Stock Hold minutes, CRM 10–25d reminder days, optional `ntfy` mobile push URL, promo banner, support hours/notes, Optional SMTP/Maps/Newsletter status, Submitted Contact Messages inbox, self-service Admin credentials rotation, `super_admin` multi-admin account creation & RBAC management, and TOTP 2FA setup/disable controls.

---

## 4. Accessibility, Responsiveness & Polish Standards

- **Zero Horizontal Overflow:** Tested at `360px`, `768px`, `1024px`, `1440px`.
- **Keyboard & Screen Reader:** Skip-to-main-content link, `:focus-visible` outline ring (`2px solid`), Esc closes modals/drawers, proper `<label for=...>` associations, `aria-live="polite"` toast notifications.
- **Interactive Clarity:** Every interactive button works; temporarily disabled states (e.g., Out of Stock, loading submission) show clear visual disabled styling and `aria-disabled` / `disabled` attributes.
- **Print Stylesheet:** Hides header/footer/nav buttons on `/order-confirmation/:orderNumber` and admin order detail prints cleanly on A4 paper.
