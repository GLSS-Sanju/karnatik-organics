import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { FestivalThemeLayer } from '../components/FestivalThemeLayer';

describe('FestivalThemeLayer', () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: false,
        media: query,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    });
  });

  it('renders nothing when no festival is active', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify(null), { status: 200, headers: { 'Content-Type': 'application/json' } }),
    );
    const { container } = render(
      <MemoryRouter>
        <FestivalThemeLayer />
      </MemoryRouter>,
    );
    await waitFor(() => expect(globalThis.fetch).toHaveBeenCalled());
    expect(container.firstChild).toBeNull();
  });

  it('renders greeting, snow pile attribute, non-blocking canvas, and visitor toggle', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: 'fest-xmas',
          slug: 'christmas',
          name: 'Christmas',
          greeting_text: 'Merry Christmas!',
          primary_color: '#991B1B',
          accent_color: '#166534',
          surface_tint: '#F8FAFC',
          banner_bg_color: '#7F1D1D',
          banner_text_color: '#FEF2F2',
          effect_type: 'snow',
          effect_intensity: 'medium',
          snow_pile_enabled: true,
          corner_art: 'holly',
          banner_image_path: null,
          offer_label: 'Gift Sets',
          offer_link: '/shop',
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    render(
      <MemoryRouter>
        <FestivalThemeLayer />
      </MemoryRouter>,
    );

    expect(await screen.findByText(/Merry Christmas!/i)).toBeInTheDocument();
    const canvas = screen.getByTestId('festival-effects-canvas');
    expect(canvas.className).toContain('pointer-events-none');
    expect(document.documentElement.getAttribute('data-festival-snow-pile')).toBe('true');

    // Visitor turns effects off -> canvas disappears and snow pile attribute clears
    fireEvent.click(screen.getByRole('button', { name: 'Turn off festival effects' }));
    expect(screen.queryByTestId('festival-effects-canvas')).not.toBeInTheDocument();
    expect(document.documentElement.getAttribute('data-festival-snow-pile')).toBeNull();
    expect(window.localStorage.getItem('ko_festival_effects')).toBe('off');
  });

  it('suppresses canvas effects when prefers-reduced-motion is enabled', async () => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: query.includes('prefers-reduced-motion'),
        media: query,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    });
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: 'fest-diwali',
          slug: 'deepavali',
          name: 'Deepavali',
          greeting_text: 'Happy Deepavali!',
          primary_color: '#9A3412',
          accent_color: '#FBBF24',
          surface_tint: '#FFFBEB',
          banner_bg_color: '#451A03',
          banner_text_color: '#FEF08A',
          effect_type: 'diyas_sparkles',
          effect_intensity: 'high',
          snow_pile_enabled: false,
          corner_art: 'diya',
          banner_image_path: null,
          offer_label: null,
          offer_link: null,
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    render(
      <MemoryRouter>
        <FestivalThemeLayer />
      </MemoryRouter>,
    );

    expect(await screen.findByText(/Happy Deepavali!/i)).toBeInTheDocument();
    expect(screen.queryByTestId('festival-effects-canvas')).not.toBeInTheDocument();
  });
});
