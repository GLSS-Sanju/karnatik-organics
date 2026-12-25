import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { PageBlockRenderer } from '../components/PageBlockRenderer';
import { ToastProvider } from '../context/ToastContext';

describe('PageBlockRenderer', () => {
  it('safely renders structured blocks without executing script strings', () => {
    render(
      <MemoryRouter>
        <ToastProvider>
          <PageBlockRenderer
            blocks={[
              {
                id: 'b1',
                type: 'heading_text',
                heading: 'Deepavali Gift Boxes',
                subheading: 'Limited Edition',
                body: 'Crafted safely <img src=x onerror=alert(1)>',
                align: 'center',
                button_label: 'Browse Soaps',
                button_link: '/shop',
              },
              {
                id: 'b2',
                type: 'offer_strip',
                heading: 'Festive Bundle',
                highlight_text: 'Save on curated soap packs',
                discount_label: '15% OFF',
              },
              {
                id: 'b3',
                type: 'faq',
                heading: 'Gift FAQs',
                items: [{ question: 'Are they handmade?', answer: 'Yes, in small batches.' }],
              },
              {
                id: 'b4',
                type: 'contact_form',
                heading: 'Ask About Bulk Orders',
                intro_text: 'Send a note to our team.',
              },
            ]}
          />
        </ToastProvider>
      </MemoryRouter>,
    );

    expect(screen.getByText('Deepavali Gift Boxes')).toBeInTheDocument();
    expect(screen.getByText('15% OFF')).toBeInTheDocument();
    expect(screen.getByText('Are they handmade?')).toBeInTheDocument();
    expect(screen.getByText('Ask About Bulk Orders')).toBeInTheDocument();
    // Script/HTML payload must be rendered strictly as literal escaped text, never as an <img> DOM element
    expect(document.querySelectorAll('img').length).toBe(0);
  });
});
