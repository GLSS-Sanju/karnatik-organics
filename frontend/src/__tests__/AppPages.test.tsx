import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { HelmetProvider } from 'react-helmet-async';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../App';
import { ApiError, apiFetch } from '../api/client';
import { AdminAuthProvider } from '../context/AdminAuthContext';
import { AuthProvider } from '../context/AuthContext';
import { CartProvider } from '../context/CartContext';
import { StoreProvider } from '../context/StoreContext';
import { ThemeProvider } from '../context/ThemeContext';
import { ToastProvider } from '../context/ToastContext';
import { getProductPastelTheme, toWebpUrl } from '../utils/productTheme';

function renderAt(route: string) {
  return render(
    <HelmetProvider>
      <ThemeProvider>
        <ToastProvider>
          <StoreProvider>
            <AuthProvider>
              <AdminAuthProvider>
                <CartProvider>
                  <MemoryRouter initialEntries={[route]}>
                    <AppRoutes />
                  </MemoryRouter>
                </CartProvider>
              </AdminAuthProvider>
            </AuthProvider>
          </StoreProvider>
        </ToastProvider>
      </ThemeProvider>
    </HelmetProvider>
  );
}

describe('Karnatik Organics Multi-Page Routing & UI', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/api/v1/public/store-info')) {
          return new Response(
            JSON.stringify({
              business_name: 'Karnatik Organics',
              business_email: 'Karnatikorganics@gmail.com',
              business_phone: '+91-7899898719',
              whatsapp_number: '+91-7899898719',
              business_address:
                '118/119, Manohar Layout, Abbalagere 1st Hobli, Basavana Ganguru, Shivamogga, Karnataka 577204, India',
              shipping_fee_inr: '60.00',
              free_shipping_threshold_inr: '799.00',
              cod_enabled: true,
              upi_manual_enabled: false,
              upi_vpa: '',
              upi_payee_name: 'Karnatik Organics',
              newsletter_enabled: false,
              google_maps_embed_url: '',
              payment_gateway_enabled: false,
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/auth/session')) {
          return new Response(JSON.stringify({ authenticated: false, user: null }), {
            status: 200,
          });
        }
        if (url.includes('/api/v1/admin/auth/session')) {
          return new Response(JSON.stringify({ authenticated: false, admin: null }), {
            status: 200,
          });
        }
        if (url.includes('/api/v1/products')) {
          return new Response(
            JSON.stringify([
              {
                id: '00000000-0000-0000-0000-000000000001',
                sku: 'KO-SOAP-001',
                name: 'Coconut Radiance',
                slug: 'coconut-radiance',
                short_description: '[Sample Placeholder] Handmade soap',
                price_inr: '199.00',
                weight_grams: 100,
                category_id: '00000000-0000-0000-0000-000000000010',
                category_name: 'Handmade Soaps',
                is_featured: true,
                is_bestseller: true,
                is_active: true,
                is_placeholder_data: true,
                available_quantity: 25,
                stock_status: 'in_stock',
                primary_image: '/images/products/coconut-radiance.jpg',
                ingredients: 'Coconut oil, palm oil, castor oil, safflower oil, virgin coconut oil, kaolin clay',
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ]),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/categories')) {
          return new Response(
            JSON.stringify([
              {
                id: '00000000-0000-0000-0000-000000000010',
                name: 'Handmade Soaps',
                slug: 'handmade-soaps',
                description: null,
                is_active: true,
              },
            ]),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify({}), { status: 200 });
      })
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('renders the Home Page hero and featured collection', async () => {
    renderAt('/');
    expect(
      screen.getByRole('heading', { name: /Give your Skin The Real Soap\./i })
    ).toBeInTheDocument();
    const badgesImg = screen.getByAltText(/Karnatik Organics quality badges: 100% Organic/i);
    expect(badgesImg).toBeInTheDocument();
    expect(badgesImg).toHaveAttribute('width', '652');
    expect(badgesImg).toHaveAttribute('height', '120');
    const matches = await screen.findAllByText('Coconut Radiance');
    expect(matches.length).toBeGreaterThanOrEqual(1);
  });

  it('renders the Shop Page with search and sort controls', async () => {
    renderAt('/shop');
    expect(screen.getByRole('heading', { name: /Shop Karnatik Organics/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/Search products/i)).toBeInTheDocument();
    expect(await screen.findByText('Coconut Radiance')).toBeInTheDocument();
  });

  it('redirects /admin/login to the unified storefront Login page', async () => {
    renderAt('/admin/login');
    expect(
      await screen.findByRole('heading', { name: /^Login$/i })
    ).toBeInTheDocument();
    expect(screen.getByLabelText(/Email address or username/i)).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /Admin Console/i })).not.toBeInTheDocument();
  });

  it('renders Custom 404 page on unknown routes', () => {
    renderAt('/does-not-exist');
    expect(screen.getByRole('heading', { name: /Page Not Found/i })).toBeInTheDocument();
  });

  it('surfaces specific 422 field validation details in ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        new Response(
          JSON.stringify({
            error: {
              code: 'validation_error',
              message: 'Please check the submitted fields and try again.',
              details: [
                {
                  field: 'body.mobile_number',
                  message: 'Enter a valid 10-digit Indian mobile number.',
                },
              ],
            },
          }),
          { status: 422 }
        )
      )
    );

    await expect(
      apiFetch('/api/v1/auth/register', { method: 'GET' })
    ).rejects.toThrow('Mobile number: Enter a valid 10-digit Indian mobile number.');
  });

  it('renders My Account inline login when signed out', async () => {
    renderAt('/account');
    expect(await screen.findByRole('heading', { name: /^Login$/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Log in/i })).toBeInTheDocument();
    expect(screen.getByText(/Lost your password\?/i)).toBeInTheDocument();
  });

  it('renders Contact Us and Our Story with verified business details', async () => {
    renderAt('/contact');
    expect(
      screen.getByRole('heading', { name: /Let’s make your ritual easier\./i })
    ).toBeInTheDocument();
    expect(
      (await screen.findAllByText('Karnatikorganics@gmail.com')).length
    ).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText('+91-7899898719').length).toBeGreaterThanOrEqual(1);

    renderAt('/about');
    expect(screen.getByRole('heading', { name: /Our roots\./i })).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: /Made slowly\. Chosen thoughtfully\./i })
    ).toBeInTheDocument();
  });

  it('renders HomePage error banner with Retry and recovers on retry', async () => {
    let productAttempts = 0;
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/api/v1/public/store-info')) {
          return new Response(
            JSON.stringify({
              business_name: 'Karnatik Organics',
              business_email: 'Karnatikorganics@gmail.com',
              business_phone: '+91-7899898719',
              whatsapp_number: '+91-7899898719',
              business_address: 'Shivamogga, Karnataka, India',
              shipping_fee_inr: '60.00',
              free_shipping_threshold_inr: '799.00',
              cod_enabled: true,
              upi_manual_enabled: false,
              upi_vpa: '',
              upi_payee_name: 'Karnatik Organics',
              newsletter_enabled: false,
              google_maps_embed_url: '',
              payment_gateway_enabled: false,
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/auth/session')) {
          return new Response(JSON.stringify({ authenticated: false, user: null }), { status: 200 });
        }
        if (url.includes('/api/v1/admin/auth/session')) {
          return new Response(JSON.stringify({ authenticated: false, admin: null }), { status: 200 });
        }
        if (url.includes('/api/v1/products')) {
          productAttempts += 1;
          if (productAttempts <= 2) {
            return new Response(
              JSON.stringify({ detail: 'Temporary backend error' }),
              { status: 503 }
            );
          }
          return new Response(
            JSON.stringify([
              {
                id: '00000000-0000-0000-0000-000000000001',
                sku: 'KO-SOAP-001',
                name: 'Coconut Radiance',
                slug: 'coconut-radiance',
                short_description: '[Sample Placeholder] Handmade soap',
                price_inr: '199.00',
                weight_grams: 100,
                category_id: '00000000-0000-0000-0000-000000000010',
                category_name: 'Handmade Soaps',
                is_featured: true,
                is_bestseller: true,
                is_active: true,
                is_placeholder_data: true,
                available_quantity: 25,
                stock_status: 'in_stock',
                primary_image: '/images/products/coconut-radiance.jpg',
                ingredients: 'Coconut oil',
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ]),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify({}), { status: 200 });
      })
    );

    renderAt('/');
    expect(await screen.findByText(/Could not load featured soaps/i)).toBeInTheDocument();
    const retryBtn = screen.getByRole('button', { name: /Retry/i });
    fireEvent.click(retryBtn);
    const recovered = await screen.findAllByText('Coconut Radiance');
    expect(recovered.length).toBeGreaterThanOrEqual(1);
  });

  it('maps aborted requests in apiFetch to 408 timeout error', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        throw new DOMException('The operation was aborted.', 'AbortError');
      })
    );

    await expect(apiFetch('/api/v1/health')).rejects.toSatisfy(
      (err: unknown) => err instanceof ApiError && err.status === 408 && /timed out/i.test(err.message)
    );
  });

  it('renders announcement bar, Why Choose Us, Brand Story, and interactive FAQ', async () => {
    renderAt('/');
    expect(
      screen.getByText(/Discover the goodness of nature with our handmade organic soaps\./i)
    ).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: /Why Choose Karnatik Organics\?/i })
    ).not.toHaveClass('sr-only');
    expect(
      screen.getByRole('heading', { name: /Customer Voices/i })
    ).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: /Pure Care, Naturally/i })
    ).toBeInTheDocument();

    const callLinks = await screen.findAllByRole('link', { name: /Call Karnatik Organics|Call Us/i });
    expect(callLinks.length).toBeGreaterThanOrEqual(2);
    for (const link of callLinks) {
      expect(link).toHaveAttribute('href', 'tel:+917899898719');
    }

    const syntheticBtn = screen.getByRole('button', {
      name: /Do your soaps contain synthetic fragrances\?/i,
    });
    expect(syntheticBtn).toHaveAttribute('aria-expanded', 'false');
    fireEvent.click(syntheticBtn);
    expect(syntheticBtn).toHaveAttribute('aria-expanded', 'true');
  });

  it('assigns distinct pastel stages to all five signature Karnatik soaps', () => {
    const names = [
      'Coconut Radiance Soap',
      'Lavender Meadow Soap',
      'Marine Green Soap',
      'French Rose Soap',
      'Lemon Fresh Soap',
    ];
    const themes = names.map((n) => getProductPastelTheme(n));
    const uniqueStageBgs = new Set(themes.map((t) => t.stageBg));
    expect(uniqueStageBgs.size).toBe(5);
  });

  it('renders price range filters and in-stock toggle on ShopPage', async () => {
    renderAt('/shop');
    const minInput = screen.getByLabelText(/Minimum price INR/i);
    const maxInput = screen.getByLabelText(/Maximum price INR/i);
    const stockToggle = screen.getByRole('checkbox', { name: /In stock only/i });

    expect(minInput).toBeInTheDocument();
    expect(maxInput).toBeInTheDocument();
    expect(stockToggle).toBeInTheDocument();
    expect(await screen.findByText('Coconut Radiance')).toBeInTheDocument();
  });

  it('derives WebP URLs strictly for bundled /images assets', () => {
    expect(toWebpUrl('/images/products/collection-banner.png')).toBe(
      '/images/products/collection-banner.webp'
    );
    expect(toWebpUrl('/images/brand/botanical-craft.jpg')).toBe(
      '/images/brand/botanical-craft.webp'
    );
    expect(toWebpUrl('/media/products/uploaded-photo.jpg')).toBeNull();
    expect(toWebpUrl('/images/products/already.webp')).toBeNull();
  });

  it('renders Ingredients page from live catalogue data', async () => {
    renderAt('/ingredients');
    expect(
      await screen.findByRole('heading', {
        name: /Thoughtfully Chosen Ingredients for Healthy, Nourished Skin/i,
      })
    ).toBeInTheDocument();
    expect(await screen.findByText('Coconut Radiance')).toBeInTheDocument();
  });

  it('redirects /admin/audit-logs to unified Login when unauthenticated', async () => {
    renderAt('/admin/audit-logs');
    expect(
      await screen.findByRole('heading', { name: /^Login$/i })
    ).toBeInTheDocument();
  });

  it('populates Open Graph preview, Twitter Card, and FAQ/WebSite JSON-LD SEO tags', async () => {
    renderAt('/');
    await waitFor(() => {
      const ogImage = document.querySelector('meta[property="og:image"]');
      expect(ogImage).not.toBeNull();
      expect(ogImage?.getAttribute('content')).toContain('/images/brand/og-preview.jpg');

      const twitterCard = document.querySelector('meta[name="twitter:card"]');
      expect(twitterCard?.getAttribute('content')).toBe('summary_large_image');
    });

    const ldScripts = Array.from(
      document.querySelectorAll('script[type="application/ld+json"]')
    ).map((el) => el.textContent || '');
    expect(ldScripts.some((txt) => txt.includes('"FAQPage"') && txt.includes('"SearchAction"'))).toBe(
      true
    );

    const footerSitemap = screen.getByRole('link', { name: /^Sitemap$/i });
    expect(footerSitemap).toHaveAttribute('href', '/sitemap.xml');
  });

  it('renders live Store Onboarding & Launch Checklist on Admin Dashboard', async () => {
    window.history.pushState({}, '', '/admin/dashboard');
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/api/v1/public/store-info')) {
          return new Response(
            JSON.stringify({
              business_name: 'Karnatik Organics',
              business_email: 'Karnatikorganics@gmail.com',
              business_phone: '+91-7899898719',
              whatsapp_number: '+91-7899898719',
              business_address: 'Shivamogga, Karnataka',
              shipping_fee_inr: '60.00',
              free_shipping_threshold_inr: '799.00',
              cod_enabled: true,
              upi_manual_enabled: false,
              upi_vpa: '',
              upi_payee_name: 'Karnatik Organics',
              newsletter_enabled: false,
              google_maps_embed_url: '',
              payment_gateway_enabled: false,
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/admin/auth/session')) {
          return new Response(
            JSON.stringify({
              authenticated: true,
              admin: {
                id: '00000000-0000-0000-0000-000000000099',
                email: 'owner@karnatik.test',
                username: 'owner',
                display_name: 'Owner',
                role_name: 'super_admin',
                permissions: [
                  'reports.read',
                  'products.read',
                  'settings.manage',
                  'crm.manage',
                  'notifications.read',
                  'admins.manage',
                ],
                totp_enabled: false,
              },
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/admin/users')) {
          return new Response(
            JSON.stringify([
              {
                id: '00000000-0000-0000-0000-000000000099',
                email: 'owner@karnatik.test',
                username: 'owner',
                display_name: 'Owner',
                role: 'super_admin',
                is_active: true,
                totp_enabled: false,
                last_login_at: null,
                created_at: new Date().toISOString(),
              },
            ]),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/admin/dashboard')) {
          return new Response(
            JSON.stringify({
              total_revenue_inr: '1200.00',
              confirmed_orders: 3,
              gross_sales_inr: '1200.00',
              total_discounts_inr: '100.00',
              total_cost_inr: '450.00',
              net_profit_inr: '650.00',
              net_loss_inr: '0.00',
              total_orders: 3,
              pending_orders: 1,
              completed_orders: 2,
              cancelled_orders: 0,
              total_customers: 2,
              total_products: 1,
              low_stock_count: 0,
              low_stock_products: [],
              recent_orders: [],
              sales_overview: [],
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/admin/crm/followups') || url.includes('/api/v1/admin/notifications')) {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        if (url.includes('/api/v1/admin/products')) {
          return new Response(
            JSON.stringify([
              {
                id: '00000000-0000-0000-0000-000000000001',
                sku: 'KO-SOAP-001',
                name: 'Coconut Radiance',
                slug: 'coconut-radiance',
                short_description: 'Handmade soap',
                price_inr: '199.00',
                weight_grams: 100,
                category_id: '00000000-0000-0000-0000-000000000010',
                category_name: 'Handmade Soaps',
                is_featured: true,
                is_bestseller: true,
                is_active: true,
                is_placeholder_data: true,
                available_quantity: 25,
                stock_status: 'in_stock',
                primary_image: '/images/products/coconut-radiance.jpg',
                ingredients: 'Coconut oil',
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ]),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify({ authenticated: false, user: null }), { status: 200 });
      })
    );

    try {
      renderAt('/admin/dashboard');
      expect(
        await screen.findByRole('heading', { name: /Store Onboarding & Launch Checklist/i })
      ).toBeInTheDocument();
      expect(await screen.findByText(/3 \/ 5 Complete/i)).toBeInTheDocument();
      expect(screen.getByText(/Net Profit \/ Loss/i)).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: /Dashboard CRM/i })).toBeInTheDocument();
      expect(
        screen.getByText(/1 product\(s\) still marked as sample placeholder/i)
      ).toBeInTheDocument();
      expect(
        await screen.findByRole('heading', { name: /Change My Admin Username & Password/i })
      ).toBeInTheDocument();
      expect(
        screen.getByRole('heading', { name: /Create & Maintain Admin Accounts/i })
      ).toBeInTheDocument();
      expect(screen.getByText(/1 Active \/ 6 Target Seats/i)).toBeInTheDocument();
    } finally {
      window.history.pushState({}, '', '/');
    }
  });

  it('renders RefundPolicyPage, CookieConsentBanner, discounted prices, and 24h locked cancel button', async () => {
    window.localStorage.removeItem('ko_cookie_consent_v1');
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/api/v1/public/store-info')) {
          return new Response(
            JSON.stringify({
              business_name: 'Karnatik Organics',
              business_email: 'Karnatikorganics@gmail.com',
              business_phone: '+91-7899898719',
              whatsapp_number: '+91-7899898719',
              business_address: 'Shivamogga, Karnataka',
              shipping_fee_inr: '60.00',
              free_shipping_threshold_inr: '799.00',
              cod_enabled: true,
              upi_manual_enabled: false,
              upi_vpa: '',
              upi_payee_name: 'Karnatik Organics',
              newsletter_enabled: false,
              google_maps_embed_url: '',
              payment_gateway_enabled: false,
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/auth/session')) {
          return new Response(
            JSON.stringify({
              authenticated: true,
              user: {
                id: 'cust-1',
                full_name: 'Asha Rao',
                email: 'asha@example.com',
                mobile_number: '9876543210',
                created_at: new Date().toISOString(),
              },
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/orders/KO-2026-0009')) {
          return new Response(
            JSON.stringify({
              id: 'ord-9',
              order_number: 'KO-2026-0009',
              customer_name_snapshot: 'Asha Rao',
              customer_email_snapshot: 'asha@example.com',
              customer_mobile_snapshot: '9876543210',
              subtotal_inr: '199.00',
              discount_inr: '20.00',
              coupon_code: 'FESTIVAL27',
              coupon_discount_percent: '10.00',
              shipping_charge_inr: '60.00',
              total_inr: '239.00',
              status: 'shipped',
              tracking_stage: 'Near Your Location',
              tracking_location: 'Shivamogga Hub',
              expected_delivery_date: '2026-12-20',
              gps_verified: true,
              payment_method: 'cod',
              payment_status: 'pending',
              item_count: 1,
              can_cancel: false,
              cancel_locked_reason: '24-hour cancellation window has expired.',
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
              shipping_address_snapshot: {
                recipient_name: 'Asha Rao',
                mobile_number: '9876543210',
                address_line1: '12 Main Rd',
                city: 'Shivamogga',
                state: 'Karnataka',
                postal_code: '577204',
              },
              customer_notes: null,
              cancelled_reason: null,
              items: [
                {
                  id: 'oi-1',
                  product_id: 'p-1',
                  product_name_snapshot: 'Coconut Radiance',
                  weight_grams_snapshot: 100,
                  unit_price_inr: '199.00',
                  quantity: 1,
                  line_total_inr: '199.00',
                },
              ],
              payments: [],
              status_history: [],
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/products')) {
          return new Response(
            JSON.stringify([
              {
                id: 'p-1',
                sku: 'KO-SOAP-001',
                name: 'Coconut Radiance',
                slug: 'coconut-radiance',
                short_description: 'Small-batch coconut soap',
                price_inr: '200.00',
                discount_percent: '15.00',
                effective_price_inr: '170.00',
                weight_grams: 100,
                category_id: 'c-1',
                category_name: 'Handmade Soaps',
                is_featured: true,
                is_bestseller: true,
                is_active: true,
                is_placeholder_data: false,
                available_quantity: 12,
                stock_status: 'in_stock',
                primary_image: '/images/products/coconut-radiance.jpg',
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ]),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify({ authenticated: false, admin: null }), { status: 200 });
      })
    );

    try {
      const firstView = renderAt('/refund-policy');
      expect(await screen.findByRole('heading', { name: /Refund & Cancellation Policy/i })).toBeInTheDocument();
      expect(await screen.findByText(/Strictly Necessary Security Cookies/i)).toBeInTheDocument();
      fireEvent.click(screen.getByRole('button', { name: /Essential Only/i }));
      await waitFor(() => {
        expect(screen.queryByText(/Strictly Necessary Security Cookies/i)).not.toBeInTheDocument();
      });
      firstView.unmount();

      renderAt('/orders/KO-2026-0009/track');
      const lockedBtn = await screen.findByRole('button', { name: /Cancel Locked/i });
      expect(lockedBtn).toBeDisabled();
      expect(screen.getByText(/Near Your Location/i)).toBeInTheDocument();
      expect(screen.getByText(/Shivamogga Hub/i)).toBeInTheDocument();
    } finally {
      window.history.pushState({}, '', '/');
    }
  });

  it('renders timed top offer bar, 6-digit customer delivery OTP, verified purchase badge, and super-admin ledger', async () => {
    const futureEnd = new Date(Date.now() + 2 * 3600 * 1000).toISOString();
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/api/v1/public/store-info')) {
          return new Response(
            JSON.stringify({
              business_name: 'Karnatik Organics',
              business_email: 'Karnatikorganics@gmail.com',
              business_phone: '+91-7899898719',
              whatsapp_number: '+91-7899898719',
              business_address: 'Shivamogga, Karnataka',
              shipping_fee_inr: '60.00',
              free_shipping_threshold_inr: '799.00',
              cod_enabled: true,
              upi_manual_enabled: true,
              upi_vpa: 'karnatik@upi',
              upi_payee_name: 'Karnatik Organics',
              newsletter_enabled: false,
              google_maps_embed_url: '',
              payment_gateway_enabled: false,
              promo_banner_enabled: true,
              promo_banner_text: 'Monsoon Glow Sale',
              promo_offer_percent: '15',
              promo_offer_code: 'GLOW15',
              promo_starts_at: new Date(Date.now() - 3600 * 1000).toISOString(),
              promo_ends_at: futureEnd,
              promo_offer_live: true,
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/auth/session')) {
          return new Response(
            JSON.stringify({
              authenticated: true,
              user: {
                id: 'u-1',
                full_name: 'Meera Nair',
                email: 'meera@example.com',
                mobile_number: '9876543210',
                is_active: true,
                created_at: new Date().toISOString(),
              },
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/admin/auth/session')) {
          return new Response(
            JSON.stringify({
              authenticated: true,
              admin: {
                id: 'a-1',
                email: 'admin@karnatikorganics.in',
                username: 'superadmin',
                display_name: 'Super Admin',
                role: 'super_admin',
                totp_enabled: false,
                permissions: [
                  'reports.read',
                  'investments.manage',
                  'data.reset',
                  'coupons.manage',
                  'admins.manage',
                  'products.read',
                  'crm.manage',
                  'orders.read',
                  'orders.update',
                  'delivery.otp_override',
                ],
              },
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/orders/KO-2026-OTP1')) {
          return new Response(
            JSON.stringify({
              id: 'o-otp-1',
              order_number: 'KO-2026-OTP1',
              customer_name_snapshot: 'Meera Nair',
              customer_email_snapshot: 'meera@example.com',
              customer_mobile_snapshot: '9876543210',
              subtotal_inr: '398.00',
              discount_inr: '0.00',
              shipping_charge_inr: '60.00',
              total_inr: '458.00',
              status: 'out_for_delivery',
              tracking_stage: 'Out for Delivery',
              tracking_location: 'Shivamogga Local Courier',
              expected_delivery_date: '2026-12-25',
              gps_verified: true,
              delivery_otp_ready: true,
              customer_delivery_otp: '739204',
              payment_method: 'cod',
              payment_status: 'pending_collection',
              item_count: 1,
              can_cancel: false,
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
              shipping_address_snapshot: {
                recipient_name: 'Meera Nair',
                mobile_number: '9876543210',
                address_line1: '24 Palm Road',
                city: 'Shivamogga',
                state: 'Karnataka',
                postal_code: '577204',
              },
              customer_notes: null,
              cancelled_reason: null,
              items: [],
              payments: [],
              status_history: [],
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/products/coconut-radiance')) {
          return new Response(
            JSON.stringify({
              id: 'p-1',
              sku: 'KO-SOAP-001',
              name: 'Coconut Radiance',
              slug: 'coconut-radiance',
              short_description: 'Small-batch coconut soap',
              description: 'Pure coconut milk soap.',
              price_inr: '200.00',
              weight_grams: 100,
              category_id: 'c-1',
              category_name: 'Handmade Soaps',
              is_featured: true,
              is_bestseller: true,
              is_active: true,
              is_placeholder_data: false,
              available_quantity: 3,
              stock_status: 'low_stock',
              primary_image: '/images/products/coconut-radiance.jpg',
              ingredients: 'Cold-pressed coconut oil',
              benefits: 'Deep hydration',
              usage_instructions: 'Lather gently',
              storage_instructions: 'Keep dry',
              images: [],
              reviews: [
                {
                  id: 'rev-1',
                  reviewer_name: 'Ananya K',
                  rating: 5,
                  title: 'Creamy lather',
                  comment: 'Loved the botanical aroma.',
                  verified_purchase: true,
                  created_at: new Date().toISOString(),
                },
              ],
              average_rating: 5,
              review_count: 1,
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/admin/dashboard')) {
          return new Response(
            JSON.stringify({
              total_customers: 4,
              total_orders: 3,
              total_products: 5,
              total_revenue_inr: '1250.00',
              confirmed_orders: 3,
              total_discounts_inr: '100.00',
              total_cost_inr: '450.00',
              shipping_collected_inr: '60.00',
              net_profit_inr: '800.00',
              net_loss_inr: '0.00',
              total_invested_inr: '2500.00',
              inventory_cost_value_inr: '900.00',
              investment_net_balance_inr: '-1250.00',
              pending_orders: 1,
              completed_orders: 2,
              cancelled_orders: 0,
              low_stock_count: 1,
              low_stock_products: [],
              recent_orders: [],
              sales_overview: [],
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/admin/investments')) {
          return new Response(
            JSON.stringify({
              total_invested_inr: '2500.00',
              total_sales_inr: '1250.00',
              gross_sales_inr: '1350.00',
              cogs_sold_inr: '450.00',
              inventory_cost_value_inr: '900.00',
              net_profit_inr: '800.00',
              net_loss_inr: '0.00',
              investment_net_balance_inr: '-1250.00',
              entries: [],
            }),
            { status: 200 }
          );
        }
        if (url.includes('/api/v1/admin/users')) {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        if (url.includes('/api/v1/admin/crm/followups')) {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        if (url.includes('/api/v1/admin/notifications')) {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        if (url.includes('/api/v1/products')) {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        return new Response(JSON.stringify([]), { status: 200 });
      })
    );

    const trackView = renderAt('/orders/KO-2026-OTP1/track');
    expect(await screen.findByText('15% OFF')).toBeInTheDocument();
    expect(screen.getByText('Monsoon Glow Sale')).toBeInTheDocument();
    expect(screen.queryByText('GLOW15')).not.toBeInTheDocument();
    expect(await screen.findByText('739204')).toBeInTheDocument();
    trackView.unmount();

    const prodView = renderAt('/products/coconut-radiance');
    expect(await screen.findByText(/Verified Purchase/i)).toBeInTheDocument();
    expect(screen.getByText(/Only 3 left/i)).toBeInTheDocument();
    prodView.unmount();

    window.history.pushState({}, '', '/admin/dashboard');
    try {
      const adminView = renderAt('/admin/dashboard');
      expect(
        await screen.findByRole('heading', { name: /Super-Admin Investment vs Sales Ledger/i })
      ).toBeInTheDocument();
      expect(
        screen.getByRole('heading', { name: /Super-Admin Data Reset & Factory Wipe/i })
      ).toBeInTheDocument();
      adminView.unmount();
    } finally {
      window.history.pushState({}, '', '/');
    }
  });
});
