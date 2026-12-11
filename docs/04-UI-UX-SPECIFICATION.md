# UI/UX Design Specification — Karnatik Organics

**Document Version:** 1.0  
**Date:** 2026-12-10

---

## 1. Brand & Visual Direction

**Aesthetic Tone:** Botanical, grounded, calm, handcrafted, trustworthy.  
> **Note on Visual Assets:** Because no reference website screenshots or real soap photographs were provided in the workspace, this specification defines an original visual design system built around Karnataka botanicals and clean apothecary minimalism. Initial product imagery uses clearly marked `[SAMPLE PLACEHOLDER]` local SVG botanical soap cards until real studio/product photographs are uploaded via `/admin/products`.

### 1.1 Color Palette (Light & Dark Modes)

| Token | Light Mode Hex | Dark Mode Hex | Usage |
|---|---|---|---|
| `--bg-primary` | `#FAF7F2` (Warm Cream) | `#121814` (Deep Pine Night) | Main page background |
| `--bg-surface` | `#FFFFFF` (Crisp Ivory) | `#1B241E` (Moss Slate) | Cards, modals, checkout summary |
| `--bg-subtle` | `#EFE9DD` (Natural Beige) | `#232F27` (Muted Canopy) | Highlight sections, ingredient pills, footer |
| `--brand-primary` | `#234D32` (Forest Green) | `#5FA878` (Sage Mint) | Primary CTAs, active nav, headings accent |
| `--brand-hover` | `#193824` | `#74BC8D` | Button hover states |
| `--accent-earth` | `#9C6644` (Terracotta Earth) | `#C78E6B` (Warm Clay) | Badges, artisan highlights, secondary tags |
| `--accent-pastel` | `#DCE8DC` (Soft Botanical Pastel) | `#263B2D` | Trust badges, soft callout banners |
| `--text-primary` | `#1E241E` (Charcoal Bark) | `#F3F1EB` (Soft Cream) | Body copy, headings |
| `--text-muted` | `#5C655D` | `#A7B2A8` | Subtitles, metadata, weights |
| `--border-subtle` | `#DFD8CA` | `#2E3B32` | Card borders, table dividers |
| `--status-success` | `#2E6F40` | `#52B788` | In stock, delivered, success toasts |
| `--status-warning` | `#B76E1D` | `#E09F3E` | Low stock, pending verification |
| `--status-danger` | `#A63434` | `#E06C6C` | Out of stock, errors, cancellation |

### 1.2 Typography & Scale
- **Display / Headings Font:** `'Cormorant Garamond'` or `'Playfair Display'` (with clean serif fallback `Georgia, serif`, bundled locally via `@fontsource` or clean system/self-hosted font files so zero external CDN dependency is required on offline/LAN servers!).
- **Body / UI Font:** `'Inter'` or `'Plus Jakarta Sans'` (bundled locally via `@fontsource` + `system-ui, sans-serif` fallback).
- **Scale:** `h1` (`clamp(2rem, 4vw, 3.25rem)`), `h2` (`1.875rem`), `h3` (`1.375rem`), body (`1rem` / 16px, line-height `1.65`).

---

## 2. Storefront Page Inventory & Structure (14+ Pages)

### Navigation Chrome
- **Sticky Header:** Brand logo (`Karnatik Organics`), Links (`Home`, `Shop`, `Ingredients`, `About`, `Contact`), Inline/Expandable Search Bar, Dark Mode Toggle (`Sun`/`Moon`), Cart Button with live badge count, Account Menu (`Login` / `Register` or `My Account` + `Logout`), Mobile Drawer menu (`< 768px`).
- **Footer:** Brand mission snippet, Quick Links (`Shop`, `About`, `Ingredients`, `Contact`, `Terms`, `Privacy`), Business Contact Info (from live Store Settings), Optional Newsletter form (only rendered if enabled in Settings), Back-to-Top floating/footer button, Dynamic Copyright year.

### Page Breakdown

1. **`/` — Home Page**
   - Hero Banner: Headline, subheadline, "Shop Now" button (`/shop`), "Explore Ingredients" secondary link, hero botanical soap visual (clearly labeled sample placeholder until real photo uploaded).
   - Featured Soaps Grid (top active items from API).
   - Best-Selling Soaps section (driven by live order volume or featured flags).
   - "Why Choose Karnatik Organics?" 4-pillar grid (Handmade Small-Batch, Transparent Ingredients, Locally Crafted in Karnataka, Zero Harsh Additives—framed as editable brand highlights without unverified regulatory claims).
   - Handmade Soap Process & Natural Ingredients preview cards.
   - Customer Testimonials (live approved DB reviews; clean empty-state card if none published yet).
   - Interactive FAQ Accordion (accessible `aria-expanded`, keyboard Enter/Space support).
   - Optional Newsletter Subscription (visible only when `newsletter_enabled = true`).

2. **`/shop` — Shop / Products Page**
   - Search bar (`q`), Category filter pills/dropdown, Price Sort (`Featured`, `Price: Low to High`, `Price: High to Low`, `Newest`).
   - Responsive product grid (`1 col` mobile, `2 cols` tablet, `3-4 cols` desktop).
   - Product Card: Image (`loading="lazy"`), Stock badge (`In Stock`, `Low Stock`, `Out of Stock`), Name, Weight (`e.g. 100g`), Short description, Price (`₹...`), **Add to Cart** & **Buy Now** buttons.
   - Clean Empty State when filters return 0 results with "Reset Filters" button.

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
- `/admin/dashboard`: 6 KPI cards + Daily/Monthly Revenue SVG Chart + Order Status distribution + Low-Stock Alert panel + Recent Orders table.
- `/admin/customers`: Searchable table (ID, Name, Email, Mobile, Joined Date, Status badge, Order Count), slide-over/modal Customer Order History viewer, Activate/Suspend confirmation modal. Zero password/token fields anywhere.
- `/admin/products`: Searchable product table + Create/Edit Product Drawer/Modal + Multi-Image Upload & Reorder manager + Delete Confirmation Modal + Active/Inactive toggle.
- `/admin/orders`: Filterable orders table + Order Detail Modal (items, address, payment status update, delivery status transition dropdown with note, status history timeline).
- `/admin/inventory`: Stock levels overview with Low-Stock / Out-of-Stock filter tabs + Stock Adjustment modal (positive/negative delta + reason) + Inventory Transaction ledger table.
- `/admin/reports`: Date-range picker + Period grouping (Daily/Weekly/Monthly) + Product-wise & Best-Seller tables + **Export CSV** and **Export Excel (.xlsx)** buttons.
- `/admin/settings`: Tabbed configuration for Store Info, Shipping & Payment toggles, Optional SMTP/Maps/Newsletter status, Admin 2FA TOTP setup QR, and Security Audit Logs viewer.

---

## 4. Accessibility, Responsiveness & Polish Standards

- **Zero Horizontal Overflow:** Tested at `360px`, `768px`, `1024px`, `1440px`.
- **Keyboard & Screen Reader:** Skip-to-main-content link, `:focus-visible` outline ring (`2px solid`), Esc closes modals/drawers, proper `<label for=...>` associations, `aria-live="polite"` toast notifications.
- **Interactive Clarity:** Every interactive button works; temporarily disabled states (e.g., Out of Stock, loading submission) show clear visual disabled styling and `aria-disabled` / `disabled` attributes.
- **Print Stylesheet:** Hides header/footer/nav buttons on `/order-confirmation/:orderNumber` and admin order detail prints cleanly on A4 paper.
