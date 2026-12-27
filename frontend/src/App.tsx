import { lazy, Suspense, useEffect } from 'react';
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom';
import { HelmetProvider } from 'react-helmet-async';
import { StorefrontLayout } from './components/StorefrontLayout';
import { AdminAuthProvider } from './context/AdminAuthContext';
import { AuthProvider } from './context/AuthContext';
import { CartProvider } from './context/CartContext';
import { StoreProvider } from './context/StoreContext';
import { ThemeProvider } from './context/ThemeContext';
import { ToastProvider } from './context/ToastContext';
import { AboutPage } from './pages/AboutPage';
import { ContactPage } from './pages/ContactPage';
import { HomePage } from './pages/HomePage';
import { LoginPage } from './pages/LoginPage';
import { NotFoundPage } from './pages/NotFoundPage';
import { ShopPage } from './pages/ShopPage';

// Route-based code splitting for secondary storefront pages and isolated Admin Console
const AdminAuditLogsPage = lazy(() =>
  import('./admin/AdminAuditLogsPage').then((m) => ({ default: m.AdminAuditLogsPage })),
);
const AdminBannersPage = lazy(() =>
  import('./admin/AdminBannersPage').then((m) => ({ default: m.AdminBannersPage })),
);
const AdminCouponsPage = lazy(() =>
  import('./admin/AdminCouponsPage').then((m) => ({ default: m.AdminCouponsPage })),
);
const AdminContentPage = lazy(() =>
  import('./admin/AdminContentPage').then((m) => ({ default: m.AdminContentPage })),
);
const AdminCustomersPage = lazy(() =>
  import('./admin/AdminCustomersPage').then((m) => ({ default: m.AdminCustomersPage })),
);
const AdminDashboardPage = lazy(() =>
  import('./admin/AdminDashboardPage').then((m) => ({ default: m.AdminDashboardPage })),
);
const AdminFestivalsPage = lazy(() =>
  import('./admin/AdminFestivalsPage').then((m) => ({ default: m.AdminFestivalsPage })),
);
const AdminInventoryPage = lazy(() =>
  import('./admin/AdminInventoryPage').then((m) => ({ default: m.AdminInventoryPage })),
);
const AdminOrdersPage = lazy(() =>
  import('./admin/AdminOrdersPage').then((m) => ({ default: m.AdminOrdersPage })),
);
const AdminPagesPage = lazy(() =>
  import('./admin/AdminPagesPage').then((m) => ({ default: m.AdminPagesPage })),
);
const AdminProductsPage = lazy(() =>
  import('./admin/AdminProductsPage').then((m) => ({ default: m.AdminProductsPage })),
);
const AdminReportsPage = lazy(() =>
  import('./admin/AdminReportsPage').then((m) => ({ default: m.AdminReportsPage })),
);
const AdminSettingsPage = lazy(() =>
  import('./admin/AdminSettingsPage').then((m) => ({ default: m.AdminSettingsPage })),
);
const AdminSpinWheelPage = lazy(() =>
  import('./admin/AdminSpinWheelPage').then((m) => ({ default: m.AdminSpinWheelPage })),
);
const AdminTickerPage = lazy(() =>
  import('./admin/AdminTickerPage').then((m) => ({ default: m.AdminTickerPage })),
);
const AdminVideosPage = lazy(() =>
  import('./admin/AdminVideosPage').then((m) => ({ default: m.AdminVideosPage })),
);

const CartPage = lazy(() => import('./pages/CartPage').then((m) => ({ default: m.CartPage })));
const CheckoutPage = lazy(() =>
  import('./pages/CheckoutPage').then((m) => ({ default: m.CheckoutPage })),
);
const CustomerDashboardPage = lazy(() =>
  import('./pages/CustomerDashboardPage').then((m) => ({ default: m.CustomerDashboardPage })),
);
const CustomPage = lazy(() =>
  import('./pages/CustomPage').then((m) => ({ default: m.CustomPage })),
);
const ForgotPasswordPage = lazy(() =>
  import('./pages/ForgotPasswordPage').then((m) => ({ default: m.ForgotPasswordPage })),
);
const IngredientsPage = lazy(() =>
  import('./pages/IngredientsPage').then((m) => ({ default: m.IngredientsPage })),
);
const PrivacyPage = lazy(() =>
  import('./pages/LegalPages').then((m) => ({ default: m.PrivacyPage })),
);
const RefundPolicyPage = lazy(() =>
  import('./pages/LegalPages').then((m) => ({ default: m.RefundPolicyPage })),
);
const TermsPage = lazy(() =>
  import('./pages/LegalPages').then((m) => ({ default: m.TermsPage })),
);
const OrderConfirmationPage = lazy(() =>
  import('./pages/OrderConfirmationPage').then((m) => ({ default: m.OrderConfirmationPage })),
);
const OrderTrackingPage = lazy(() =>
  import('./pages/OrderTrackingPage').then((m) => ({ default: m.OrderTrackingPage })),
);
const ProductDetailPage = lazy(() =>
  import('./pages/ProductDetailPage').then((m) => ({ default: m.ProductDetailPage })),
);
const RegisterPage = lazy(() =>
  import('./pages/RegisterPage').then((m) => ({ default: m.RegisterPage })),
);
const ResetPasswordPage = lazy(() =>
  import('./pages/ResetPasswordPage').then((m) => ({ default: m.ResetPasswordPage })),
);

function RouteLoadingFallback() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-16 text-center text-sm text-[var(--text-muted)]">
      Loading page...
    </div>
  );
}

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

function StorefrontRoutesLayout() {
  return (
    <StorefrontLayout>
      <Outlet />
    </StorefrontLayout>
  );
}

export function AppRoutes() {
  return (
    <Suspense fallback={<RouteLoadingFallback />}>
      <Routes>
        {/* Unified Login: redirect legacy /admin/login to the single storefront login */}
        <Route path="/admin/login" element={<Navigate to="/login" replace />} />
        <Route path="/admin" element={<Navigate to="/admin/dashboard" replace />} />
        <Route path="/admin/dashboard" element={<AdminDashboardPage />} />
        <Route path="/admin/customers" element={<AdminCustomersPage />} />
        <Route path="/admin/products" element={<AdminProductsPage />} />
        <Route path="/admin/content" element={<AdminContentPage />} />
        <Route path="/admin/banners" element={<AdminBannersPage />} />
        <Route path="/admin/ticker" element={<AdminTickerPage />} />
        <Route path="/admin/videos" element={<AdminVideosPage />} />
        <Route path="/admin/festivals" element={<AdminFestivalsPage />} />
        <Route path="/admin/pages" element={<AdminPagesPage />} />
        <Route path="/admin/coupons" element={<AdminCouponsPage />} />
        <Route path="/admin/spin-wheel" element={<AdminSpinWheelPage />} />
        <Route path="/admin/orders" element={<AdminOrdersPage />} />
        <Route path="/admin/inventory" element={<AdminInventoryPage />} />
        <Route path="/admin/reports" element={<AdminReportsPage />} />
        <Route path="/admin/audit-logs" element={<AdminAuditLogsPage />} />
        <Route path="/admin/settings" element={<AdminSettingsPage />} />

        {/* Public & Customer Storefront Routes */}
        <Route element={<StorefrontRoutesLayout />}>
          <Route path="/" element={<HomePage />} />
          <Route path="/shop" element={<ShopPage />} />
          <Route path="/products/:slug" element={<ProductDetailPage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="/ingredients" element={<IngredientsPage />} />
          <Route path="/contact" element={<ContactPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />
          <Route path="/cart" element={<CartPage />} />
          <Route path="/checkout" element={<CheckoutPage />} />
          <Route path="/order-confirmation/:orderNumber" element={<OrderConfirmationPage />} />
          <Route path="/account" element={<CustomerDashboardPage />} />
          <Route path="/orders/:orderNumber/track" element={<OrderTrackingPage />} />
          <Route path="/terms" element={<TermsPage />} />
          <Route path="/privacy" element={<PrivacyPage />} />
          <Route path="/refund-policy" element={<RefundPolicyPage />} />
          <Route path="/p/:slug" element={<CustomPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </Suspense>
  );
}

export default function App() {
  return (
    <HelmetProvider>
      <ThemeProvider>
        <ToastProvider>
          <StoreProvider>
            <AuthProvider>
              <AdminAuthProvider>
                <CartProvider>
                  <BrowserRouter>
                    <ScrollToTop />
                    <AppRoutes />
                  </BrowserRouter>
                </CartProvider>
              </AdminAuthProvider>
            </AuthProvider>
          </StoreProvider>
        </ToastProvider>
      </ThemeProvider>
    </HelmetProvider>
  );
}
