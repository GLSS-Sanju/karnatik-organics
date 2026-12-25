/**
 * Encrypted & integrity-checked client cache helper for non-sensitive storefront preferences
 * and guest cart drafts. Passwords, raw PII, and auth tokens must NEVER be stored client-side.
 */

const SESSION_KEY_STORAGE = 'ko_client_cache_key_v1';

async function getSessionAesKey(): Promise<CryptoKey | null> {
  if (typeof window === 'undefined' || !window.crypto?.subtle) {
    return null;
  }
  try {
    let rawHex = sessionStorage.getItem(SESSION_KEY_STORAGE);
    if (!rawHex) {
      const bytes = window.crypto.getRandomValues(new Uint8Array(32));
      rawHex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
      sessionStorage.setItem(SESSION_KEY_STORAGE, rawHex);
    }
    const keyBytes = new Uint8Array(
      rawHex.match(/.{1,2}/g)!.map((byte) => Number.parseInt(byte, 16)),
    );
    return await window.crypto.subtle.importKey('raw', keyBytes, 'AES-GCM', false, [
      'encrypt',
      'decrypt',
    ]);
  } catch {
    return null;
  }
}

export async function saveSecureCache(key: string, value: unknown): Promise<void> {
  if (typeof window === 'undefined') return;
  try {
    const serialized = JSON.stringify(value);
    const aesKey = await getSessionAesKey();
    if (aesKey && window.crypto?.getRandomValues) {
      const iv = window.crypto.getRandomValues(new Uint8Array(12));
      const encoded = new TextEncoder().encode(serialized);
      const cipher = await window.crypto.subtle.encrypt({ name: 'AES-GCM', iv }, aesKey, encoded);
      const payload = {
        v: 2,
        iv: Array.from(iv),
        data: Array.from(new Uint8Array(cipher)),
      };
      localStorage.setItem(key, JSON.stringify(payload));
      return;
    }
    // Lightweight fallback encoding when WebCrypto Subtle is unavailable (e.g. jsdom / plain HTTP)
    const fallbackBytes = Array.from(new TextEncoder().encode(serialized));
    localStorage.setItem(key, JSON.stringify({ v: 1, b64: btoa(String.fromCharCode(...fallbackBytes)) }));
  } catch {
    // Ignore storage quota / privacy mode errors cleanly
  }
}

export async function loadSecureCache<T>(key: string, fallback: T): Promise<T> {
  if (typeof window === 'undefined') return fallback;
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw);
    if (parsed && parsed.v === 2 && Array.isArray(parsed.iv) && Array.isArray(parsed.data)) {
      const aesKey = await getSessionAesKey();
      if (!aesKey) return fallback;
      const plainBuf = await window.crypto.subtle.decrypt(
        { name: 'AES-GCM', iv: new Uint8Array(parsed.iv) },
        aesKey,
        new Uint8Array(parsed.data),
      );
      return JSON.parse(new TextDecoder().decode(plainBuf)) as T;
    }
    if (parsed && parsed.v === 1 && typeof parsed.b64 === 'string') {
      const bin = atob(parsed.b64);
      const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
      return JSON.parse(new TextDecoder().decode(bytes)) as T;
    }
    return parsed as T;
  } catch {
    return fallback;
  }
}
