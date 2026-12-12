# Security Architecture — Karnatik Organics

**Priority:** Highest (Core Architectural Pillar)

--- 
## 2. Authentication & Password Security Controls

1. **Password Hashing:** `argon2-cffi` (Argon2id with OWASP-recommended parameters: memory cost ≥ 64 MiB, time cost ≥ 3, parallelism = 1/4). No plain-text storage, no reversible encryption.
2. **Cryptographic Credential & PII Protection at Rest:** Login usernames/emails (`users.email_hash`), mobile numbers (`customer_profiles.mobile_hash`), and newsletter entries (`newsletter_subscribers.email_hash`) are stored as keyed 64-char **HMAC-SHA256** blind-index digests. Stored customer/admin PII (`email`, `full_name`, `mobile_number`, `addresses`, order customer/address snapshots, and contact inquiries) is encrypted transparently at rest via Fernet (**AES-128-CBC + HMAC-SHA256**).
3. **Password Policy:** Minimum 10 characters, at least 1 uppercase, 1 lowercase, 1 digit, and 1 special character; rejects common leaked passwords/email substrings.
4. **Zero Password Leakage Rule:**
   - `password_hash`, `token_hash`, and `totp_secret_encrypted` are excluded from every Pydantic response schema.
   - Admin customer endpoints serialize **only** ID, full name, email, mobile, registration date, account status, and order metadata.
   - Forgot-password never reveals an existing password and never leaks whether an email is registered.
5. **Dual-Scope Session Isolation:**
   - `ko_customer_session` (`SameSite=Lax`, `HttpOnly`, `Secure` when HTTPS) and `ko_admin_session` (`SameSite=Strict`, `HttpOnly`, `Secure` when HTTPS) are verified against distinct `session_scope` values in the database (`user_sessions`, PostgreSQL or MySQL/MariaDB).
   - Logging in as a customer can **never** satisfy an admin dependency, and logging out immediately sets `revoked_at = NOW()`.
6. **Brute-Force Protection:**
   - Dedicated sliding-window rate limiter on `/auth/login`, `/auth/register`, `/auth/forgot-password`, `/admin/auth/login`, `/admin/auth/totp/*`, `/checkout`, `/products?search=`, and `/public/contact|newsletter`. When behind a local proxy (`127.0.0.1` / `::1`), client IPs are resolved strictly from validated `X-Real-IP` or the rightmost `X-Forwarded-For` hop (never trusting client-spoofed left hops).
7. **Optional Admin MFA (TOTP):**
   - Admins can enroll RFC 6238 TOTP (`pyotp`) via `/admin/settings` and validate a 6-digit time-based code at `/admin/login`.
- **Parameterized Queries:** 100% SQLAlchemy bound parameters (`select(...)`, `text(...).
---

## 3. API, Transport & Application Hardening

bindparams(...)`). Zero string concatenation in SQL.
- **XSS Prevention:** React escapes rendered text by default (`dangerouslySetInnerHTML` forbidden); backend sanitizes/strips HTML tags from user text inputs (reviews, contact messages, names); `Content-Security-Policy` header blocks inline script execution.
- **CSRF Defense:** Double-submit `ko_csrf_token` cookie + `X-CSRF-Token` request header verification + strict `Origin`/`Referer` allowlist check on state-changing requests.
- **IDOR Prevention:** All customer order, tracking, cancel, profile, and address endpoints filter explicitly with `WHERE user_id = current_customer.id` and return `404 Not Found` or `403 Forbidden` cleanly.
- **CORS:** Strictly configured from `.env` (`CORS_ALLOWED_ORIGINS`); no wildcard `*` with credentials.
- **Error Handling & Debug Mode:** `APP_ENV=production` disables FastAPI `/docs`, `/redoc`, `/openapi.json`, and installs global exception handlers returning generic error codes while logging structured details server-side.
- **CSV Formula Injection Mitigation:** Exported CSV/Excel cells starting with `=`, `+`, `-`, `@`, `\t`, `\r` are safely prefixed with `'` or written as string cells.

---

## 4. File Upload Security

1. Admin-only authenticated upload endpoint (`products.write` permission).
2. Allowlist extensions only: `.jpg`, `.jpeg`, `.png`, `.webp` (**no `.svg` uploads** from browsers due to embedded `<script>` XSS risk).
3. Maximum upload size enforced both at Nginx (`client_max_body_size 5M`) and FastAPI (`<= 5 MB`).
4. Actual binary content inspected via `Pillow` (`Image.open()` + `verify()`), then **re-encoded cleanly** to WebP/JPEG/PNG to strip EXIF GPS data and neutralize any polyglot payload.
5. Saved under random UUID filename (`<uuid>.webp`) inside `UPLOAD_DIR/products/`, completely outside executable code/static JS folders.
6. Served with `X-Content-Type-Options: nosniff` and `Content-Security-Policy: default-src 'none'`.

---

## 5. Physical Server & Infrastructure Security

-  le `audit_logs` entries.All 11 links referenced in README.md verified present on disk (MISSING= []); waiting for the final pytest (task-1904) and TypeScript + Vite + Vitest (task-1905) verification runs to finish.

…\new page karnatik $
Set-Location "c:\Users\Sanjay G L\Desktop\new page karnatik\frontend"; .\node_modules\.bin\tsc.cmd -b; $TSC_EXIT=$LASTEXITCODE; Write-Output "TSC_EXIT=$TSC_EXIT"; if ($TSC_EXIT -eq 0) { .\node_modules\.bin\vite.cmd build; Write-Output "BUILD_EXIT=$LASTEXITCODE" } ; npm test; Write-Output "TEST_EXIT=$LASTEXITCODE"

TSC_EXIT=0
vite v6.4.6 building for production...
transforming...
✓ 1643 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                                  2.66 kB │ gzip:  0.88 kB
dist/assets/index-DJ1y4WDy.css                  48.70 kB │ gzip:  9.09 kB
dist/assets/triangle-alert-_eB3hyOF.js           0.43 kB │ gzip:  0.31 kB
dist/assets/printer-qBLdOsye.js                  0.49 kB │ gzip:  0.34 kB
dist/assets/trash-2-YQjgdn8Y.js                  0.53 kB │ gzip:  0.35 kB
dist/assets/package-CDxkEshg.js                  0.93 kB │ gzip:  0.47 kB
dist/assets/ConfirmModal-DJXeCLZT.js             1.40 kB │ gzip:  0.70 kB
dist/assets/LegalPages-Kye-By3q.js               2.07 kB │ gzip:  0.93 kB
dist/assets/ForgotPasswordPage-CFEWYttP.js       2.24 kB │ gzip:  1.15 kB
dist/assets/ResetPasswordPage-CWICiSfd.js        2.48 kB │ gzip:  1.08 kB
dist/assets/IngredientsPage-2sVmKLAj.js          3.29 kB │ gzip:  1.49 kB
dist/assets/AdminLoginPage-DpLRm243.js           3.42 kB │ gzip:  1.56 kB
dist/assets/OrderStatusBadge-W766uEmE.js         3.60 kB │ gzip:  1.39 kB
dist/assets/AdminAuditLogsPage-BmFtYwxu.js       4.39 kB │ gzip:  1.70 kB
dist/assets/CartPage-BgkD8gAk.js                 4.64 kB │ gzip:  1.68 kB
dist/assets/RegisterPage-vSylu3yB.js             4.97 kB │ gzip:  1.91 kB
dist/assets/OrderTrackingPage-yLvJ47oU.js        4.99 kB │ gzip:  2.05 kB
dist/assets/OrderConfirmationPage-DEpoXyxj.js    5.01 kB │ gzip:  1.74 kB
dist/assets/AdminReportsPage-BcQC2xAv.js         6.27 kB │ gzip:  1.75 kB
dist/assets/AdminLayout-ClSu4mjW.js              7.44 kB │ gzip:  2.49 kB
dist/assets/AdminInventoryPage-CHfuyecR.js       7.46 kB │ gzip:  2.44 kB
dist/assets/AdminCustomersPage-nje-hPIx.js       7.64 kB │ gzip:  2.77 kB
dist/assets/AdminOrdersPage-CnvG3-Re.js          9.32 kB │ gzip:  2.81 kB
dist/assets/AdminSettingsPage-BLV9QUac.js        9.99 kB │ gzip:  2.73 kB
dist/assets/CheckoutPage-BMfKfsKX.js            10.14 kB │ gzip:  3.05 kB
dist/assets/AdminDashboardPage-Cs7KfOa6.js      10.16 kB │ gzip:  3.43 kB
dist/assets/ProductDetailPage-M_meO_QY.js       10.81 kB │ gzip:  3.68 kB
dist/assets/CustomerDashboardPage-7LhgZRM0.js   11.44 kB │ gzip:  3.45 kB
dist/assets/AdminProductsPage-CWFgxhEY.js       17.42 kB │ gzip:  4.54 kB
dist/assets/index-7U7X3zFJ.js                  125.61 kB │ gzip: 33.71 kB
dist/assets/react-vendor-B5NnOWoI.js           182.36 kB │ gzip: 60.13 kB
✓ built in 5.92s
BUILD_EXIT=0

> karnatik-organics-frontend@1.0.0 test
> vitest run

Error: EPERM: operation not permitted, open 'C:\Users\Sanjay G L\package.json'
    at Object.readFileSync (node:fs:484:20)
    at read (file:///C:/Users/Sanjay%20G%20L/Desktop/new%20page%20karnatik/frontend/node_modules/vitest/dist/chunks/nativeModuleRunner.9xPIMzi7.js:565:26)
    at getPackageScopeConfig (file:///C:/Users/Sanjay%20G%20L/Desktop/new%20page%20karnatik/frontend/node_modules/vitest/dist/chunks/nativeModuleRunner.9xPIMzi7.js:656:27)
    at packageResolve (file:///C:/Users/Sanjay%20G%20L/Desktop/new%20page%20karnatik/frontend/node_modules/vitest/dist/chunks/nativeModuleRunner.9xPIMzi7.js:1833:25)
    at moduleResolve (file:///C:/Users/Sanjay%20G%20L/Desktop/new%20page%20karnatik/frontend/node_modules/vitest/dist/chunks/nativeModuleRunner.9xPIMzi7.js:1977:18)
    at _tryModuleResolve (file:///C:/Users/Sanjay%20G%20L/Desktop/new%20page%20karnatik/frontend/node_modules/vitest/dist/chunks/nativeModuleRunner.9xPIMzi7.js:2022:12)
    at _resolve$1 (file:///C:/Users/Sanjay%20G%20L/Desktop/new%20page%20karnatik/frontend/node_modules/vitest/dist/chunks/nativeModuleRunner.9xPIMzi7.js:2077:16)
    at resolveSync (file:///C:/Users/Sanjay%20G%20L/Desktop/new%20page%20karnatik/frontend/node_modules/vitest/dist/chunks/nativeModuleRunner.9xPIMzi7.js:2110:10)
    at resolvePathSync (file:///C:/Users/Sanjay%20G%20L/Desktop/new%20page%20karnatik/frontend/node_modules/vitest/dist/chunks/nativeModuleRunner.9xPIMzi7.js:2113:24)
    at _resolve (file:///C:/Users/Sanjay%20G%20L/Desktop/new%20page%20karnatik/frontend/node_modules/vitest/dist/chunks/nativeModuleRunner.9xPIMzi7.js:2284:22) {
  errno: -4048,
  code: 'EPERM',
  syscall: 'open',
  path: 'C:\\Users\\Sanjay G L\\package.json'
}
 MISSING DEPENDENCY  Cannot find dependency 'jsdom'


 RUN  v5.1.2 C:/Users/Sanjay G L/Desktop/new page karnatik/frontend

stderr | src/__tests__/AppPages.test.tsx > Karnatik Organics Multi-Page Routing & UI > renders Custom 404 page on unknown routes
Warning: An update to AuthProvider inside a test was not wrapped in act(...).

When testing, code that causes React state updates should be wrapped into act(...):

act(() => {
  /* fire events that update state */
});
/* assert on the output */

This ensures that you're testing the behavior the user would see in the browser. Learn more at https://reactjs.org/link/wrap-tests-with-act
    at AuthProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/AuthContext.tsx:7:25)
    at StoreProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/StoreContext.tsx:23:26)
    at ToastProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/ToastContext.tsx:6:26)
    at ThemeProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/ThemeContext.tsx:6:26)
    at _HelmetProvider (C:\Users\Sanjay G L\Desktop\new page karnatik\frontend\node_modules\react-helmet-async\lib\index.js:483:5)
Warning: An update to StoreProvider inside a test was not wrapped in act(...).

When testing, code that causes React state updates should be wrapped into act(...):

act(() => {
  /* fire events that update state */
});
/* assert on the output */

This ensures that you're testing the behavior the user would see in the browser. Learn more at https://reactjs.org/link/wrap-tests-with-act
    at StoreProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/StoreContext.tsx:23:26)
    at ToastProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/ToastContext.tsx:6:26)
    at ThemeProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/ThemeContext.tsx:6:26)
    at _HelmetProvider (C:\Users\Sanjay G L\Desktop\new page karnatik\frontend\node_modules\react-helmet-async\lib\index.js:483:5)

stderr | src/__tests__/AppPages.test.tsx > Karnatik Organics Multi-Page Routing & UI > renders Contact Us and Our Story with verified business details
Warning: An update to AuthProvider inside a test was not wrapped in act(...).

When testing, code that causes React state updates should be wrapped into act(...):

act(() => {
  /* fire events that update state */
});
/* assert on the output */

This ensures that you're testing the behavior the user would see in the browser. Learn more at https://reactjs.org/link/wrap-tests-with-act
    at AuthProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/AuthContext.tsx:7:25)
    at StoreProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/StoreContext.tsx:23:26)
    at ToastProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/ToastContext.tsx:6:26)
    at ThemeProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/ThemeContext.tsx:6:26)
    at _HelmetProvider (C:\Users\Sanjay G L\Desktop\new page karnatik\frontend\node_modules\react-helmet-async\lib\index.js:483:5)
Warning: An update to StoreProvider inside a test was not wrapped in act(...).

When testing, code that causes React state updates should be wrapped into act(...):

act(() => {
  /* fire events that update state */
});
/* assert on the output */

This ensures that you're testing the behavior the user would see in the browser. Learn more at https://reactjs.org/link/wrap-tests-with-act
    at StoreProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/StoreContext.tsx:23:26)
    at ToastProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/ToastContext.tsx:6:26)
    at ThemeProvider (C:/Users/Sanjay G L/Desktop/new page karnatik/frontend/src/context/ThemeContext.tsx:6:26)
    at _HelmetProvider (C:\Users\Sanjay G L\Desktop\new page karnatik\frontend\node_modules\react-helmet-async\lib\index.js:483:5)

 ✓ src/__tests__/AppPages.test.tsx (17 tests) 1310ms
   ✓ Karnatik Organics Multi-Page Routing & UI (17)
     ✓ renders the Home Page hero and featured collection 312ms

 Test Files  1 passed (1)
      Tests  17 passed (17)
   Start at  18:44:56
   Duration  4.02s (environment 38%, tests 35%, import 12%, setup 11%, transform 4%, worker 1%)

TEST_EXIT=1
