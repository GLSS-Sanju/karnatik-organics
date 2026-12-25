import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { SpinWheelWidget } from '../components/SpinWheelWidget';
import { AuthProvider } from '../context/AuthContext';
import { ToastProvider } from '../context/ToastContext';

describe('SpinWheelWidget', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('stays completely hidden when disabled by admin', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) => {
      const url = String(input);
      if (url.includes('/api/v1/public/spin-wheel')) {
        return Promise.resolve(new Response(JSON.stringify({ enabled: false, slices: [] }), { status: 200 }));
      }
      return Promise.resolve(new Response(JSON.stringify(null), { status: 401 }));
    });
    render(
      <MemoryRouter>
        <ToastProvider>
          <AuthProvider>
            <SpinWheelWidget />
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>,
    );
    await waitFor(() => expect(globalThis.fetch).toHaveBeenCalled());
    expect(screen.queryByRole('button', { name: 'Open Lucky Spin Wheel' })).not.toBeInTheDocument();
  });

  it('shows trigger button and wheel modal when enabled', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) => {
      const url = String(input);
      if (url.includes('/api/v1/public/spin-wheel')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              enabled: true,
              title: 'Festive Spin',
              subtitle: 'Win a reward',
              max_spins_per_customer: 3,
              slices: [
                { id: '1', label: '5% Off', prize_type: 'percent_off', color_hex: '#183D27', display_order: 0 },
                { id: '2', label: 'Better Luck', prize_type: 'better_luck', color_hex: '#6B7280', display_order: 1 },
                { id: '3', label: '10% Off', prize_type: 'percent_off', color_hex: '#B45309', display_order: 2 },
                { id: '4', label: 'Free Soap', prize_type: 'free_item', color_hex: '#15803D', display_order: 3 },
              ],
            }),
            { status: 200 },
          ),
        );
      }
      return Promise.resolve(new Response(JSON.stringify(null), { status: 401 }));
    });

    render(
      <MemoryRouter>
        <ToastProvider>
          <AuthProvider>
            <SpinWheelWidget />
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>,
    );

    const trigger = await screen.findByRole('button', { name: 'Open Lucky Spin Wheel' });
    fireEvent.click(trigger);
    expect(screen.getByRole('dialog', { name: 'Festive Spin' })).toBeInTheDocument();
    expect(screen.getByText('Free Soap')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Sign In to Spin' })).toBeInTheDocument();
  });
});
