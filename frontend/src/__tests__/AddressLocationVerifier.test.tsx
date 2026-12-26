import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { AddressLocationVerifier } from '../components/AddressLocationVerifier';
import { ToastProvider } from '../context/ToastContext';

const mockFetch = vi.fn();

beforeEach(() => {
  mockFetch.mockReset();
  vi.stubGlobal('fetch', mockFetch);
});

describe('AddressLocationVerifier', () => {
  it('blocks confirmation when typed PIN mismatches GPS/map PIN', async () => {
    const onChange = vi.fn();
    mockFetch.mockImplementation(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/auth/csrf')) {
        return new Response(JSON.stringify({ csrf_token: 'tok-1' }), { status: 200 });
      }
      return new Response(
        JSON.stringify({
          serviceable: true,
          gps_verified: true,
          region_label: 'Shivamogga Vinoba Nagar / Abbalagere (577204)',
          message: 'Address mismatch: typed PIN 577204 does not match GPS/map PIN 577201.',
          match_status: 'mismatch',
          can_confirm: false,
          pin_match: false,
          city_match: true,
          road_area_match: false,
          similarity_score: 25,
          map_source: 'openstreetmap',
          map_address: 'Durgigudi, Shivamogga, Karnataka 577201',
          map_city: 'Shivamogga',
          map_postal_code: '577201',
          match_reasons: ['PIN code mismatch: typed 577204 vs map GPS 577201.'],
          google_maps_url: 'https://www.google.com/maps?q=13.929900,75.568100',
          google_maps_embed_url: 'https://www.google.com/maps?q=13.929900,75.568100&z=16&output=embed',
        }),
        { status: 200 }
      );
    });

    render(
      <ToastProvider>
        <AddressLocationVerifier
          address={{
            address_line1: 'Vinoba Nagar',
            city: 'Shimoga',
            state: 'Karnataka',
            postal_code: '577204',
          }}
          onVerifiedChange={onChange}
          onApplyMapAddress={vi.fn()}
        />
      </ToastProvider>
    );

    fireEvent.click(screen.getByRole('button', { name: /Check PIN & Map Preview/i }));

    await waitFor(() => {
      expect(screen.getByText(/Location Mismatch/i)).toBeInTheDocument();
    });

    const checkbox = screen.getByRole('checkbox');
    expect(checkbox).toBeDisabled();
    expect(screen.getByRole('button', { name: /Use Detected Map PIN/i })).toBeInTheDocument();
  });

  it('enables confirmation on match and resets when address changes', async () => {
    const onChange = vi.fn();
    mockFetch.mockImplementation(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/auth/csrf')) {
        return new Response(JSON.stringify({ csrf_token: 'tok-2' }), { status: 200 });
      }
      return new Response(
        JSON.stringify({
          serviceable: true,
          gps_verified: true,
          region_label: 'Shivamogga Vinoba Nagar / Abbalagere (577204)',
          message: 'Address and GPS/map location match.',
          match_status: 'matched',
          can_confirm: true,
          pin_match: true,
          city_match: true,
          road_area_match: true,
          similarity_score: 95,
          map_source: 'openstreetmap',
          map_address: 'Manohar Layout, Abbalagere, Shivamogga, Karnataka 577204',
          map_city: 'Shivamogga',
          map_postal_code: '577204',
          match_reasons: ['PIN code matches exactly (577204).'],
          google_maps_url: 'https://www.google.com/maps?q=13.949800,75.556400',
          google_maps_embed_url: 'https://www.google.com/maps?q=13.949800,75.556400&z=16&output=embed',
        }),
        { status: 200 }
      );
    });

    const { rerender } = render(
      <ToastProvider>
        <AddressLocationVerifier
          address={{
            address_line1: 'Manohar Layout, Abbalagere',
            city: 'Shimoga',
            state: 'Karnataka',
            postal_code: '577204',
          }}
          onVerifiedChange={onChange}
        />
      </ToastProvider>
    );

    fireEvent.click(screen.getByRole('button', { name: /Check PIN & Map Preview/i }));

    await waitFor(() => {
      expect(screen.getByRole('checkbox')).not.toBeDisabled();
    });

    fireEvent.click(screen.getByRole('checkbox'));
    expect(onChange).toHaveBeenLastCalledWith(
      expect.objectContaining({ verified: true, confirmed: true })
    );

    // Changing typed PIN resets confirmation immediately
    rerender(
      <ToastProvider>
        <AddressLocationVerifier
          address={{
            address_line1: 'Manohar Layout, Abbalagere',
            city: 'Shimoga',
            state: 'Karnataka',
            postal_code: '577201',
          }}
          onVerifiedChange={onChange}
        />
      </ToastProvider>
    );

    expect(onChange).toHaveBeenLastCalledWith(
      expect.objectContaining({ verified: false, confirmed: false })
    );
  });
});
