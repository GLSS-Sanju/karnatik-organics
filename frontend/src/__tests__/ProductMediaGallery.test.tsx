import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { ProductMediaGallery } from '../components/ProductMediaGallery';

describe('ProductMediaGallery', () => {
  const images = [
    { id: 'i1', file_path: '/images/products/coconut-radiance.jpg', alt_text: 'Front view', display_order: 0, is_primary: true },
    { id: 'i2', file_path: '/images/products/lavender-meadow.jpg', alt_text: 'Back view', display_order: 1, is_primary: false },
  ];
  const videos = [
    {
      id: 'v1',
      product_id: 'p1',
      title: 'How we pour it',
      label: 'how_its_made',
      webm_path: '/media/home/videos/demo.webm',
      mp4_path: '/media/home/videos/demo.mp4',
      poster_path: '/media/home/posters/demo.webp',
      duration_seconds: 12,
      processing_status: 'ready' as const,
      display_order: 0,
    },
    {
      id: 'v2',
      product_id: 'p1',
      title: 'Still converting',
      label: 'features',
      webm_path: null,
      mp4_path: null,
      poster_path: null,
      duration_seconds: null,
      processing_status: 'converting' as const,
      display_order: 1,
    },
  ];

  it('shows photos and only ready videos, plays video only on tap, and opens fullscreen', () => {
    render(
      <ProductMediaGallery productName="Coconut Radiance" images={images} videos={videos} />,
    );

    // Non-ready video must NOT appear
    expect(screen.queryByText(/Still converting/i)).not.toBeInTheDocument();

    // Counter shows 2 photos + 1 ready video = 3 items
    expect(screen.getByText('1 / 3')).toBeInTheDocument();

    // Navigate via next arrow to photo 2 then video 3
    fireEvent.click(screen.getByRole('button', { name: 'Next media' }));
    expect(screen.getByText('2 / 3')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Next media' }));
    expect(screen.getByText('3 / 3')).toBeInTheDocument();

    // Video does NOT render <video> autoplay until user taps play button
    expect(document.querySelector('video')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Play video: How we pour it' }));
    expect(document.querySelector('video')).not.toBeNull();

    // Open and close fullscreen lightbox
    fireEvent.click(screen.getByRole('button', { name: 'Open full-screen gallery' }));
    expect(screen.getByRole('dialog', { name: 'Coconut Radiance full-screen gallery' })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.queryByRole('dialog', { name: 'Coconut Radiance full-screen gallery' })).not.toBeInTheDocument();
  });
});
