# UI/UX Design Specification — Karnatik Organics

**Document Version:** 1.1  
**Date:** 2026-12-12

---

## 1. Brand & Visual Direction

**Aesthetic Tone:** Botanical, grounded, calm, handcrafted, trustworthy (`Feel the real. Be the real.`).  
> **Visual Assets & Photography:** Uses verified Karnatik Organic Cosmetics soap packaging photography (`/images/products/*.jpg`/`.png` with `.webp` `<picture>` sources), sunlit botanical hero & craft scenes (`/images/brand/*.webp`), `og-preview.jpg` (`1200×630`), and inline botanical SVG accents (`BotanicalOrnaments.tsx`). Initial product records carry `is_placeholder_data` only where prices/formulations await business confirmation via `/admin/products`.

### 1.1 Color Palette (Light & Dark Modes from `tokens.css`)

| Token | Light Mode Hex | Dark Mode Hex | Usage |
|---|---|---|---|
| `--bg-primary` | `#F8F5EB` (Cream) | `#111914` (Deep Pine) | Main page background |
| `--bg-surface` | `#FFFDF6` (Ivory) | `#18231C` (Forest Night) | Cards, modals, checkout summary |
| `--bg-subtle` | `#EDE8D7` (Natural Sand) | `#202E25` (Muted Canopy) | Highlight sections, why-choose strip |
| `--brand-primary` | `#183D27` (Forest Green) | `#66B07F` (Sage Mint) | Primary CTAs, active nav, headings accent |
| `--brand-hover` | `#214B32` (Deep Green) | `#7DC395` | Button hover states |
| `--accent-sage` | `#A8B99A` (Sage Green) | `#4B6352` | Botanical sprigs, dividers |
| `--accent-gold` | `#C6A65B` (Muted Gold) | `#D4B46A` | Rings, stars, call pill borders |
| `--accent-earth` | `#8F6538` (Warm Earth) | `#CE9972` | Secondary category labels |
| `--accent-pastel` | `#E2EAD9` (Soft Botanical Pastel) | `#23382A` | Trust badges, callout panels |
| `--text-primary` | `#16261C` (Deep Charcoal) | `#F5F2E8` (Soft Cream) | Body copy, headings |
| `--text-muted` | `#526155` | `#A9B5AA` | Subtitles, metadata, weights |
| `--border-subtle` | `#DDD6C3` | `#2B3B30` | Card borders, table dividers |
| `--status-success` | `#214B32` | `#52B788` | In stock, delivered, success toasts |
| `--status-warning` | `#B76E1D` | `#E09F3E` | Low stock, pending verification |
| `--status-danger` | `#A63434` | `#E06C6C` | Out of stock, errors, cancellation |

### 1.2 Typography & Scale
- **Display / Headings Font:** `'Cormorant Garamond'` or `'Playfair Display'` (with clean serif fallback `Georgia, serif`, bundled locally via `@fontsource` or clean system/self-hosted font files so zero external CDN dependency is required on offline/LAN servers!).
- **Body / UI Font:** `'Inter'` or `'Plus Jakarta Sans'` (bundled locally via `@fontsource` + `system-ui, sans-serif` fallback).
- **Scale:** `h1` (`clamp(2rem, 4vw, 3.25rem)`), `h2` (`1.875rem`), `h3` (`1.375rem`), body (`1rem` / 16px, line-height `1.65`).

---

## 2. Storefront Page Inventory & Structure (14+ Pages)

### Navigation Chrome
- **Announcement Strip:** Forest-green slim banner displaying `"Discover the goodness of nature with our handmade organic soaps."` and a one-tap `Call Us: +91-7899898719` (`tel:`) badge gated on `storeInfo.business_phone`.
- **Sticky Header:** Brand logo (`Karnatik Organics` + `Feel the real. Be the real.`), Links (`Home`, `Shop`, `Ingredients`, `About`, `Contact`), Search Bar, Dark Mode Toggle (`Sun`/`Moon`), Cart Button with live badge count, Account Menu (`Login` / `Register` or `My Account` + `Logout`), Mobile Drawer menu (`< 768px` including one-tap `Call Us`).
- **Floating Quick Actions:** Fixed bottom-right `Call Us` button (opposite bottom-left `Back to top` button).
- **Footer:** Forest-green footer with brand mission, Quick Links (`Home`, `Shop`, `Ingredients`, `About`, `Contact`, `Sitemap`), Customer Support links, live Business Contact Info, conditional Newsletter subscription (`newsletter_enabled`), and dynamic Copyright year.

### Page Breakdown

1. **`/` — Home Page**
   - Hero Banner: Split botanical hero (`Give Your Skin The Real Soap.`, `Shop Now` button, `Explore Ingredients` link, preloaded WebP collection banner + backlit botanical backdrop).
   - Featured Soaps Grid (5-column desktop / 2-column mobile grid with distinct pastel stages matching each soap variant) & Best-Selling Soaps section.
   - "Why Choose Karnatik Organics?" 5-pillar strip (`Cold-Pressed Oils`, `Small-Batch Control`, `Gentle Cleansing`, `Clean Formulation`, `Real Oils & Butters`).
   - "Pure Care, Naturally" Brand Story editorial split with botanical photography + **Customer Voices** card (showing approved DB reviews or explicit verification standard).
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
    - Step/section layout: Contact Info -> Saved Address Picker or New Address Form -> Payment Method Selection (`Cash on Delivery`, plus `UPI` / `Online Gateway` only if enabled in Store Settings) -> Order Summary -> Place Order button.
    - Note for UPI (when enabled): shows merchant UPI ID / amount and optional UTR field cleanly without ever asking for card numbers, CVV, or bank PINs.

12. **`/order-confirmation/:orderNumber` — Order Confirmation**
    - Success banner, Order Number, Order Date, Status badge, Customer & Shipping Address details, Itemized product table, Payment Method & Status, Print Receipt button (`@media print` stylesheet), links to **Track Order** and **Continue Shopping**.

13. **`/account` — Customer Dashboard**
    - Tabbed/sidebar layout:
      - **Profile:** Edit permitted fields (Full Name, Mobile Number).
      - **Saved Addresses:** Add, edit, set default, delete delivery addresses.
      - **My Orders:** Order history table with status badges, payment status, View Details / Track Order actions.
      - **Security:** Change Password form + Logout button.

14. **`/orders/:orderNumber/track` — Order Tracking**
    - 6-step milestone progress stepper (`Order Placed` → `Order Confirmed` → `Processing` → `Shipped` → `Out for Delivery` → `Delivered`), plus `Cancelled` state banner if cancelled.
    - Timestamped status history log.
    - **Cancel Order** button (visible only when `status in ['order_placed', 'order_confirmed']`) triggering an accessible confirmation modal requiring confirmation.

15. **Supporting Pages:** `/terms`, `/privacy`, and Custom `/404` page with quick navigation back to `/` and `/shop`.

---

## 3. Administrator Console UI (`/admin/*`)

Completely separate layout shell (`AdminLayout`) with dark/light theme support, fixed collapsible sidebar, top bar displaying admin name + role + logout button, and strictly guarded routes:
- `/admin/login`: Clean dedicated login page (+ TOTP input step if MFA enabled).
- `/admin/dashboard`: 4 KPI summary cards + 14-Day Revenue Chart + Low-Stock Alert panel + Recent Orders table + live **Store Onboarding & Launch Checklist**.
- `/admin/customers`: Searchable table (ID, Name, Email, Mobile, Joined Date, Status badge, Order Count), Customer Order History modal, Activate/Suspend confirmation modal, and cryptographic storage notice. Zero password/token fields anywhere.
- `/admin/products`: Product table + Create/Edit Product Drawer/Modal + Category creation + Multi-Image Upload & Reorder manager + Customer Review Moderation panel (approve/hide reviews).
- `/admin/orders`: Filterable orders table + Order Detail Modal (items, address, payment status verification, delivery status transition dropdown with note, status history timeline).
- `/admin/inventory`: Stock levels overview with Low-Stock / Out-of-Stock filter tabs + Stock Adjustment modal (positive/negative delta + reason) + Inventory Transaction ledger table.
- `/admin/reports`: Period toggle (Daily/Weekly/Monthly) + Product-wise & Best-Seller tables + CSV & Excel (`.xlsx`) downloads for **Sales**, **Orders**, and **Customers**.
- `/admin/audit-logs`: Searchable security & administrative audit trail viewer (`audit.read` permission).
- `/admin/settings`: Store Info, Shipping & Payment toggles, Optional SMTP/Maps/Newsletter status, Submitted Contact Messages inbox, and Admin 2FA TOTP setup/disable controls.

---

## 4. Accessibility, Responsiveness & Polish Standards

- **Zero Horizontal Overflow:** Tested at `360px`, `768px`, `1024px`, `1440px`.
- **Keyboard & Screen Reader:** Skip-to-main-content link, `:focus-visible` outline ring (`2px solid`), Esc closes modals/drawers, proper `<label for=...>` associations, `aria-live="polite"` toast notifications.
- **Interactive Clarity:** Every interactive button works; temporarily disabled states (e.g., Out of Stock, loading submission) show clear visual disabled styling and `aria-disabled` / `disabled` attributes.
- **Print Stylesheet:** Hides header/footer/nav buttons on `/order-confirmation/:orderNumber` and admin order detail prints cleanly on A4 paper.
