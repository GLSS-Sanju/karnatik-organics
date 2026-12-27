import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiFetch } from '../api/client';
import type { PublicStoreInfo } from '../types';

const DEFAULT_STORE: PublicStoreInfo = {
  business_name: 'Karnatik Organics',
  tagline: 'Feel the real. Be the real.',
  logo_url: null,
  favicon_url: null,
  og_image_url: null,
  brand_primary_hex: '#9C2220',
  brand_hover_hex: '#7E1B19',
  branding_version: 1,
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
};

const HEX_RE = /^#[0-9A-Fa-f]{6}$/;

export function withBrandingVersion(url: string | null | undefined, version?: number): string {
  if (!url) return '';
  if (!version || version <= 1) return url;
  const sep = url.includes('?') ? '&' : '?';
  return `${url}${sep}v=${version}`;
}

interface StoreContextValue {
  storeInfo: PublicStoreInfo;
  refreshStoreInfo: () => Promise<void>;
}

const StoreContext = createContext<StoreContextValue | undefined>(undefined);

export function StoreProvider({ children }: { children: React.ReactNode }) {
  const [storeInfo, setStoreInfo] = useState<PublicStoreInfo>(DEFAULT_STORE);

  const refreshStoreInfo = useCallback(async () => {
    try {
      const data = await apiFetch<PublicStoreInfo>('/api/v1/public/store-info');
      setStoreInfo(data);
    } catch {
      // Keep safe fallback if backend is restarting
    }
  }, []);

  useEffect(() => {
    void refreshStoreInfo();
  }, [refreshStoreInfo]);

  // Apply dynamic brand colour tokens & independent favicon cleanly
  useEffect(() => {
    if (typeof document === 'undefined') return;
    const root = document.documentElement;
    const primary = storeInfo.brand_primary_hex;
    const hover = storeInfo.brand_hover_hex;
    const syncBrandVars = () => {
      const isDark = root.classList.contains('dark');
      if (!isDark && primary && HEX_RE.test(primary) && primary.toUpperCase() !== '#9C2220') {
        root.style.setProperty('--brand-primary', primary);
      } else {
        root.style.removeProperty('--brand-primary');
      }
      if (!isDark && hover && HEX_RE.test(hover) && hover.toUpperCase() !== '#7E1B19') {
        root.style.setProperty('--brand-hover', hover);
      } else {
        root.style.removeProperty('--brand-hover');
      }
    };
    syncBrandVars();

    const observer = new MutationObserver(syncBrandVars);
    observer.observe(root, { attributes: true, attributeFilter: ['class'] });

    // Independent favicon (never falls back to main website logo)
    if (storeInfo.favicon_url) {
      let iconEl = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
      if (!iconEl) {
        iconEl = document.createElement('link');
        iconEl.rel = 'icon';
        document.head.appendChild(iconEl);
      }
      iconEl.href = withBrandingVersion(storeInfo.favicon_url, storeInfo.branding_version);
      iconEl.type = storeInfo.favicon_url.endsWith('.ico') ? 'image/x-icon' : 'image/png';
    }

    return () => observer.disconnect();
  }, [
    storeInfo.brand_primary_hex,
    storeInfo.brand_hover_hex,
    storeInfo.favicon_url,
    storeInfo.branding_version,
  ]);

  return (
    <StoreContext.Provider value={{ storeInfo, refreshStoreInfo }}>
      {children}
    </StoreContext.Provider>
  );
}

export function useStoreInfo(): StoreContextValue {
  const ctx = useContext(StoreContext);
  if (!ctx) throw new Error('useStoreInfo must be used within StoreProvider');
  return ctx;
}
