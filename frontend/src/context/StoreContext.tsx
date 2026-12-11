import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiFetch } from '../api/client';
import type { PublicStoreInfo } from '../types';

const DEFAULT_STORE: PublicStoreInfo = {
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
};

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
