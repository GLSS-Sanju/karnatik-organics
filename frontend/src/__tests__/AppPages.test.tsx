import { fireEvent, render, screen } from '@testing-library/react';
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
    expect(
      screen.getByAltText(/Karnatik Organics quality badges: 100% Organic/i)
    ).toBeInTheDocument();
    const matches = await screen.findAllByText('Coconut Radiance');
    expect(matches.length).toBeGreaterThanOrEqual(1);
  });

  it('renders the Shop Page with search and sort controls', async () => {
    renderAt('/shop');
    expect(screen.getByRole('heading', { name: /Shop Karnatik Organics/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/Search products/i)).toBeInTheDocument();
    expect(await screen.findByText('Coconut Radiance')).toBeInTheDocument();
  });

  it('renders separate Admin Login page without Storefront header', async () => {
    renderAt('/admin/login');
    expect(
      await screen.findByRole('heading', { name: /Administrator Console/i })
    ).toBeInTheDocument();
    expect(screen.queryByLabelText(/Primary Navigation/i)).not.toBeInTheDocument();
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

  it('redirects /admin/audit-logs to Administrator Console when unauthenticated', async () => {
    renderAt('/admin/audit-logs');
    expect(
      await screen.findByRole('heading', { name: /Administrator Console/i })
    ).toBeInTheDocument();
  });
});
