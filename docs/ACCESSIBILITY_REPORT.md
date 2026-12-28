# Accessibility Report — Karnatik Organics (`qa-fixes`)

## Static Source Inspection Results (PASS)
- **Skip link & main landmark:** `StorefrontLayout.tsx` provides `<a href="#main-content" className="skip-link">Skip to main content</a>` and `<main id="main-content">`.
- **Dialogs:** `ConfirmModal`, `MobileInstallButton`, `ProductMediaGallery`, `SpinWheelWidget`, and `VideoRow` all declare `role="dialog"` and `aria-modal="true"`.
- **Navigation & icon buttons:** `aria-label` present on header/footer icon actions (`Submit search`, `Switch to dark/light mode`, `Shopping cart with N items`, `Toggle mobile menu` with `aria-expanded`, `Back to top`, phone/WhatsApp/email links).
- **Image alternative text:** Static scan across `frontend/src` matched every `<img>` with an `alt` attribute.
- **Heading hierarchy:** Storefront pages checked each render a semantic `<h1>` (`/login` renders `<h1>` inside `CustomerLoginCard.tsx`).

## Not Executed (Honest Status)
- **axe-core WCAG 2.2 AA automated scan, live keyboard focus-order walkthrough, screen-reader check, and computed color contrast audit:** **NOT RUN** — `axe-core` and Chrome remote debugging are unavailable locally.
