import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { HeroBannerSlider } from '../components/HeroBannerSlider';
import { ScrollingTicker } from '../components/ScrollingTicker';
import { VideoRow } from '../components/VideoRow';
import { HomepageSectionsCard } from '../admin/HomepageSectionsCard';
import { ToastProvider } from '../context/ToastContext';
import type { PublicBannersPayload, PublicTickerPayload, PublicVideosPayload } from '../types';

vi.mock('../context/AdminAuthContext', () => ({
  useAdminAuth: () => ({
    hasPermission: (perm: string) => perm === 'homepage.manage',
  }),
}));

const originalMatchMedia = window.matchMedia;

function setReducedMotion(matches: boolean) {
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: query.includes('prefers-reduced-motion') ? matches : false,
      media: query,
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
}

describe('Homepage Banner Slider, Scrolling Ticker, Video Row & Switches', () => {
  beforeEach(() => {
    setReducedMotion(false);
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  afterEach(() => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: originalMatchMedia,
    });
    vi.useRealTimers();
  });

  it('auto-advances HeroBannerSlider and pauses when pause button is clicked', () => {
    vi.useFakeTimers();
    const data: PublicBannersPayload = {
      enabled: true,
      autoplay_seconds: 3,
      show_arrows: true,
      show_dots: true,
      items: [
        {
          id: 'b1',
          title: 'Banner One',
          heading: 'First Slide',
          subtext: null,
          button_label: 'Shop',
          button_link: '/shop',
          desktop_image_path: '/media/home/banners/1.webp',
          mobile_image_path: '/media/home/banners/1_mobile.webp',
          alt_text: 'Slide 1',
          display_order: 0,
        },
        {
          id: 'b2',
          title: 'Banner Two',
          heading: 'Second Slide',
          subtext: null,
          button_label: null,
          button_link: null,
          desktop_image_path: '/media/home/banners/2.webp',
          mobile_image_path: null,
          alt_text: 'Slide 2',
          display_order: 1,
        },
      ],
    };

    const { container } = render(
      <MemoryRouter>
        <HeroBannerSlider data={data} />
      </MemoryRouter>,
    );

    const slides = container.querySelectorAll('[aria-roledescription="slide"]');
    expect(slides).toHaveLength(2);
    expect(slides[0]).toHaveAttribute('aria-hidden', 'false');
    expect(slides[1]).toHaveAttribute('aria-hidden', 'true');

    act(() => {
      vi.advanceTimersByTime(3100);
    });
    expect(slides[1]).toHaveAttribute('aria-hidden', 'false');

    // Pause rotation and verify slide stops advancing
    fireEvent.click(screen.getByRole('button', { name: 'Pause banner rotation' }));
    act(() => {
      vi.advanceTimersByTime(6000);
    });
    expect(slides[1]).toHaveAttribute('aria-hidden', 'false');
  });

  it('hides arrows, dots, and pause button when only one banner is active', () => {
    const single: PublicBannersPayload = {
      enabled: true,
      autoplay_seconds: 5,
      show_arrows: true,
      show_dots: true,
      items: [
        {
          id: 'only',
          title: 'Solo',
          heading: 'Solo Banner',
          subtext: null,
          button_label: null,
          button_link: null,
          desktop_image_path: '/media/home/banners/solo.webp',
          mobile_image_path: null,
          alt_text: 'Solo banner',
          display_order: 0,
        },
      ],
    };
    render(
      <MemoryRouter>
        <HeroBannerSlider data={single} />
      </MemoryRouter>,
    );
    expect(screen.getByText('Solo Banner')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Next banner' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Pause banner rotation' })).not.toBeInTheDocument();
  });

  it('renders ScrollingTicker items, supports coupon click-to-copy, and honours reduced motion', () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });

    const ticker: PublicTickerPayload = {
      enabled: true,
      direction: 'rtl',
      speed_seconds: 25,
      separator: '•',
      items: [
        { id: 't1', item_type: 'text', text: 'Free shipping above ₹799', link_url: null, coupon_code: null, discount_label: null },
        { id: 't2', item_type: 'product', text: 'Coconut Radiance', link_url: '/products/coconut-radiance', coupon_code: null, discount_label: null },
        { id: 't3', item_type: 'offer', text: 'Deepavali Offer', link_url: '/shop', coupon_code: null, discount_label: null },
        { id: 't4', item_type: 'coupon', text: 'Use code', link_url: null, coupon_code: 'DIWALI15', discount_label: '15% OFF' },
      ],
    };

    const { unmount } = render(
      <MemoryRouter>
        <ToastProvider>
          <ScrollingTicker data={ticker} />
        </ToastProvider>
      </MemoryRouter>,
    );

    expect(screen.getAllByText('Free shipping above ₹799').length).toBeGreaterThanOrEqual(1);
    fireEvent.click(screen.getAllByRole('button', { name: /DIWALI15/i })[0]);
    expect(writeText).toHaveBeenCalledWith('DIWALI15');

    // Reduced motion renders static wrapped list with no pause button
    unmount();
    setReducedMotion(true);
    render(
      <MemoryRouter>
        <ToastProvider>
          <ScrollingTicker data={ticker} />
        </ToastProvider>
      </MemoryRouter>,
    );
    expect(screen.queryByRole('button', { name: /Pause scrolling/i })).not.toBeInTheDocument();
  });

  it('pages VideoRow items and opens sound modal player on click', () => {
    Object.defineProperty(window, 'innerWidth', { writable: true, value: 1280 });
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockImplementation(() => Promise.resolve());
    vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => undefined);

    const videos: PublicVideosPayload = {
      enabled: true,
      visible_count: 2,
      autoplay_seconds: 10,
      items: [
        { id: 'v1', title: 'Video One', product_id: null, product_name: null, product_slug: null, product_price_inr: null, webm_path: '/media/home/videos/1.webm', mp4_path: '/media/home/videos/1.mp4', poster_path: null, duration_seconds: 10, display_order: 0 },
        { id: 'v2', title: 'Video Two', product_id: null, product_name: null, product_slug: null, product_price_inr: null, webm_path: '/media/home/videos/2.webm', mp4_path: '/media/home/videos/2.mp4', poster_path: null, duration_seconds: 12, display_order: 1 },
        { id: 'v3', title: 'Video Three', product_id: null, product_name: null, product_slug: null, product_price_inr: null, webm_path: '/media/home/videos/3.webm', mp4_path: '/media/home/videos/3.mp4', poster_path: null, duration_seconds: 15, display_order: 2 },
        { id: 'v4', title: 'Video Four', product_id: null, product_name: null, product_slug: null, product_price_inr: null, webm_path: '/media/home/videos/4.webm', mp4_path: '/media/home/videos/4.mp4', poster_path: null, duration_seconds: 14, display_order: 3 },
      ],
    };

    render(
      <MemoryRouter>
        <VideoRow data={videos} />
      </MemoryRouter>,
    );

    expect(screen.getByText('Video One')).toBeInTheDocument();
    expect(screen.queryByText('Video Three')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Next videos' }));
    expect(screen.getByText('Video Three')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Play Video Three with sound' }));
    expect(screen.getByRole('dialog', { name: 'Video Three' })).toBeInTheDocument();

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.queryByRole('dialog', { name: 'Video Three' })).not.toBeInTheDocument();
  });

  it('toggles homepage section visibility switches via HomepageSectionsCard', async () => {
    const initial = {
      home_banners_enabled: true,
      home_banner_autoplay_seconds: 5,
      home_banner_show_arrows: true,
      home_banner_show_dots: true,
      home_ticker_enabled: true,
      home_ticker_direction: 'rtl',
      home_ticker_speed_seconds: 28,
      home_ticker_separator: '•',
      home_videos_enabled: true,
      home_video_visible_count: 5,
      home_video_autoplay_seconds: 6,
    };
    const fetchMock = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
      if (url === '/api/v1/auth/csrf') {
        return Promise.resolve(new Response(JSON.stringify({ csrf_token: 'tok' }), { status: 200 }));
      }
      if (init?.method === 'PATCH') {
        return Promise.resolve(
          new Response(JSON.stringify({ ...initial, home_banners_enabled: false }), { status: 200 }),
        );
      }
      return Promise.resolve(new Response(JSON.stringify(initial), { status: 200 }));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(
      <MemoryRouter>
        <ToastProvider>
          <HomepageSectionsCard />
        </ToastProvider>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Banner Slider')).toBeInTheDocument();
    });

    const checkboxes = screen.getAllByRole('checkbox');
    fireEvent.click(checkboxes[0]);

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/v1/admin/homepage-settings',
        expect.objectContaining({ method: 'PATCH' }),
      );
    });
  });
});
