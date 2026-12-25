import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiFetch } from '../api/client';
import type { Cart, CartItem, ProductSummary } from '../types';
import { loadSecureCache, saveSecureCache } from '../utils/secureCache';
import { useCustomerAuth } from './AuthContext';
import { useStoreInfo } from './StoreContext';

const GUEST_CART_KEY = 'ko_guest_cart_v1';

interface GuestCartEntry {
  product_id: string;
  slug: string;
  name: string;
  weight_grams: number;
  original_unit_price_inr?: string;
  discount_percent?: string;
  unit_price_inr: string;
  quantity: number;
  available_quantity: number;
  stock_status: string;
  primary_image: string | null;
}

interface CartContextValue {
  cart: Cart;
  loading: boolean;
  refreshCart: () => Promise<void>;
  addToCart: (product: ProductSummary, quantity?: number) => Promise<void>;
  updateQuantity: (productId: string, quantity: number) => Promise<void>;
  removeItem: (productId: string) => Promise<void>;
  syncGuestCartOnLogin: () => Promise<void>;
}

const EMPTY_CART: Cart = {
  items: [],
  item_count: 0,
  subtotal_inr: '0.00',
  shipping_charge_inr: '0.00',
  free_shipping_threshold_inr: '799.00',
  total_inr: '0.00',
};

const CartContext = createContext<CartContextValue | undefined>(undefined);

function loadGuestEntries(): GuestCartEntry[] {
  try {
    const raw = localStorage.getItem(GUEST_CART_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function CartProvider({ children }: { children: React.ReactNode }) {
  const { customer, loading: authLoading } = useCustomerAuth();
  const { storeInfo } = useStoreInfo();
  const [cart, setCart] = useState<Cart>(EMPTY_CART);
  const [loading, setLoading] = useState(false);

  const buildGuestCart = useCallback(
    (entries: GuestCartEntry[]): Cart => {
      let subtotal = 0;
      let count = 0;
      const items: CartItem[] = entries.map((e) => {
        const unit = Number.parseFloat(e.unit_price_inr) || 0;
        const line = unit * e.quantity;
        subtotal += line;
        count += e.quantity;
        return {
          ...e,
          original_unit_price_inr: e.original_unit_price_inr ?? e.unit_price_inr,
          discount_percent: e.discount_percent ?? '0.00',
          effective_available_quantity: e.available_quantity,
          reserved_by_others: 0,
          line_total_inr: line.toFixed(2),
        };
      });
      const threshold = Number.parseFloat(storeInfo.free_shipping_threshold_inr) || 0;
      const fee = Number.parseFloat(storeInfo.shipping_fee_inr) || 0;
      const shipping =
        subtotal <= 0 ? 0 : threshold > 0 && subtotal >= threshold ? 0 : fee;
      return {
        items,
        item_count: count,
        subtotal_inr: subtotal.toFixed(2),
        shipping_charge_inr: shipping.toFixed(2),
        free_shipping_threshold_inr: threshold.toFixed(2),
        total_inr: (subtotal + shipping).toFixed(2),
      };
    },
    [storeInfo.free_shipping_threshold_inr, storeInfo.shipping_fee_inr]
  );

  const refreshCart = useCallback(async () => {
    if (customer) {
      setLoading(true);
      try {
        const data = await apiFetch<Cart>('/api/v1/cart');
        setCart(data);
      } catch {
        // Keep current/empty cart state cleanly when API is temporarily unavailable
      } finally {
        setLoading(false);
      }
    } else {
      const entries = await loadSecureCache<GuestCartEntry[]>(GUEST_CART_KEY, []);
      setCart(buildGuestCart(Array.isArray(entries) ? entries : loadGuestEntries()));
    }
  }, [buildGuestCart, customer]);

  useEffect(() => {
    if (!authLoading) {
      void refreshCart();
    }
  }, [authLoading, refreshCart]);

  const syncGuestCartOnLogin = useCallback(async () => {
    const secured = await loadSecureCache<GuestCartEntry[]>(GUEST_CART_KEY, []);
    const guestItems = Array.isArray(secured) && secured.length > 0 ? secured : loadGuestEntries();
    if (guestItems.length > 0) {
      const data = await apiFetch<Cart>('/api/v1/cart/sync', {
        method: 'POST',
        body: JSON.stringify({
          items: guestItems.map((g) => ({
            product_id: g.product_id,
            quantity: g.quantity,
          })),
        }),
      });
      localStorage.removeItem(GUEST_CART_KEY);
      setCart(data);
    } else {
      const data = await apiFetch<Cart>('/api/v1/cart');
      setCart(data);
    }
  }, []);

  const addToCart = useCallback(
    async (product: ProductSummary, quantity = 1) => {
      if (!Number.isInteger(quantity) || quantity < 1) {
        throw new Error('Quantity must be a whole number of at least 1.');
      }
      if (customer) {
        const data = await apiFetch<Cart>('/api/v1/cart/items', {
          method: 'POST',
          body: JSON.stringify({ product_id: product.id, quantity }),
        });
        setCart(data);
      } else {
        const current = await loadSecureCache<GuestCartEntry[]>(GUEST_CART_KEY, []);
        const entries = Array.isArray(current) && current.length > 0 ? current : loadGuestEntries();
        const existing = entries.find((e) => e.product_id === product.id);
        const nextQty = (existing ? existing.quantity : 0) + quantity;
        if (nextQty > product.available_quantity) {
          throw new Error(
            `Only ${product.available_quantity} units of ${product.name} are available.`
          );
        }
        const effectiveUnit = product.effective_price_inr || product.price_inr;
        const updated = existing
          ? entries.map((e) =>
              e.product_id === product.id ? { ...e, quantity: nextQty } : e
            )
          : [
              ...entries,
              {
                product_id: product.id,
                slug: product.slug,
                name: product.name,
                weight_grams: product.weight_grams,
                original_unit_price_inr: product.price_inr,
                discount_percent: product.discount_percent ?? '0.00',
                unit_price_inr: effectiveUnit,
                quantity,
                available_quantity: product.available_quantity,
                stock_status: product.stock_status,
                primary_image: product.primary_image,
              },
            ];
        await saveSecureCache(GUEST_CART_KEY, updated);
        setCart(buildGuestCart(updated));
      }
    },
    [buildGuestCart, customer]
  );

  const updateQuantity = useCallback(
    async (productId: string, quantity: number) => {
      if (!Number.isInteger(quantity)) {
        throw new Error('Quantity must be a whole number.');
      }
      if (customer) {
        const data = await apiFetch<Cart>(`/api/v1/cart/items/${productId}`, {
          method: 'PATCH',
          body: JSON.stringify({ quantity }),
        });
        setCart(data);
      } else {
        const current = await loadSecureCache<GuestCartEntry[]>(GUEST_CART_KEY, []);
        const entries = Array.isArray(current) && current.length > 0 ? current : loadGuestEntries();
        const updated =
          quantity <= 0
            ? entries.filter((e) => e.product_id !== productId)
            : entries.map((e) => {
                if (e.product_id !== productId) return e;
                if (quantity > e.available_quantity) {
                  throw new Error(`Only ${e.available_quantity} units available.`);
                }
                return { ...e, quantity };
              });
        await saveSecureCache(GUEST_CART_KEY, updated);
        setCart(buildGuestCart(updated));
      }
    },
    [buildGuestCart, customer]
  );

  const removeItem = useCallback(
    async (productId: string) => {
      if (customer) {
        const data = await apiFetch<Cart>(`/api/v1/cart/items/${productId}`, {
          method: 'DELETE',
        });
        setCart(data);
      } else {
        const current = await loadSecureCache<GuestCartEntry[]>(GUEST_CART_KEY, []);
        const entries = Array.isArray(current) && current.length > 0 ? current : loadGuestEntries();
        const updated = entries.filter((e) => e.product_id !== productId);
        await saveSecureCache(GUEST_CART_KEY, updated);
        setCart(buildGuestCart(updated));
      }
    },
    [buildGuestCart, customer]
  );

  return (
    <CartContext.Provider
      value={{
        cart,
        loading,
        refreshCart,
        addToCart,
        updateQuantity,
        removeItem,
        syncGuestCartOnLogin,
      }}
    >
      {children}
    </CartContext.Provider>
  );
}

export function useCart(): CartContextValue {
  const ctx = useContext(CartContext);
  if (!ctx) throw new Error('useCart must be used within CartProvider');
  return ctx;
}
