import { useEffect, useState } from 'react';
import { Cookie, ShieldCheck } from 'lucide-react';
import { Link } from 'react-router-dom';
import { loadSecureCache, saveSecureCache } from '../utils/secureCache';

export interface CookieConsentState {
  essential: true;
  analytics: boolean;
  thirdPartyMaps: boolean;
  decidedAt: string;
}

const CONSENT_KEY = 'ko_cookie_consent_v1';

export function useCookieConsent() {
  const [consent, setConsent] = useState<CookieConsentState | null>(null);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    void loadSecureCache<CookieConsentState | null>(CONSENT_KEY, null).then((saved) => {
      setConsent(saved);
      setLoaded(true);
    });
  }, []);

  const updateConsent = async (analytics: boolean, thirdPartyMaps: boolean) => {
    const next: CookieConsentState = {
      essential: true,
      analytics,
      thirdPartyMaps,
      decidedAt: new Date().toISOString(),
    };
    setConsent(next);
    await saveSecureCache(CONSENT_KEY, next);
    window.dispatchEvent(new CustomEvent('ko-cookie-consent-updated', { detail: next }));
  };

  return { consent, loaded, updateConsent };
}

export function CookieConsentBanner() {
  const { consent, loaded, updateConsent } = useCookieConsent();
  const [customize, setCustomize] = useState(false);
  const [analytics, setAnalytics] = useState(false);
  const [thirdPartyMaps, setThirdPartyMaps] = useState(true);

  const visible = loaded && !consent;

  useEffect(() => {
    if (typeof document === 'undefined') return;
    if (visible) {
      document.documentElement.setAttribute('data-cookie-banner', 'open');
    } else {
      document.documentElement.removeAttribute('data-cookie-banner');
    }
    return () => {
      document.documentElement.removeAttribute('data-cookie-banner');
    };
  }, [visible]);

  if (!visible) return null;

  return (
    <aside
      aria-label="Cookie and Privacy Consent"
      style={{ bottom: 'calc(1rem + env(safe-area-inset-bottom, 0px))' }}
      className="no-print fixed left-4 right-4 z-50 mx-auto max-w-4xl rounded-2xl border border-[#C6A65B]/50 bg-[#9C2220] p-4 text-xs text-[#F8F5EB] shadow-2xl sm:p-5"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <Cookie className="mt-0.5 h-5 w-5 shrink-0 text-[#C6A65B]" aria-hidden="true" />
          <div>
            <p className="font-semibold text-[#FFFDF6]">
              Strictly Necessary Security Cookies &amp; Privacy Controls
            </p>
            <p className="mt-1 leading-relaxed text-[#E4DFCE]">
              Essential HttpOnly session and CSRF cookies keep your cart and login secure. Optional
              analytics and third-party Google Maps embeds require your consent. See our{' '}
              <Link to="/privacy" className="underline text-[#C6A65B]">
                Privacy Policy
              </Link>{' '}
              and{' '}
              <Link to="/refund-policy" className="underline text-[#C6A65B]">
                Refund Policy
              </Link>
              .
            </p>
          </div>
        </div>

        <div className="flex flex-wrap shrink-0 gap-2">
          <button
            type="button"
            onClick={() => setCustomize((v) => !v)}
            className="rounded-full border border-white/25 px-3 py-1.5 font-semibold text-[#F8F5EB] hover:bg-white/10"
          >
            {customize ? 'Hide Options' : 'Manage'}
          </button>
          <button
            type="button"
            onClick={() => void updateConsent(false, false)}
            className="rounded-full border border-white/25 px-3 py-1.5 font-semibold text-[#F8F5EB] hover:bg-white/10"
          >
            Essential Only
          </button>
          <button
            type="button"
            onClick={() => void updateConsent(true, true)}
            className="rounded-full bg-[#C6A65B] px-4 py-1.5 font-bold text-[#9C2220] hover:bg-[#d6b76c]"
          >
            Accept All
          </button>
        </div>
      </div>

      {customize && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-white/15 pt-3">
          <div className="flex flex-wrap gap-4">
            <span className="inline-flex items-center gap-1.5 text-[#E2B9B8]">
              <ShieldCheck className="h-3.5 w-3.5" /> Essential Auth/CSRF (Always Active)
            </span>
            <label className="inline-flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={analytics}
                onChange={(e) => setAnalytics(e.target.checked)}
              />
              Local Usage Analytics
            </label>
            <label className="inline-flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={thirdPartyMaps}
                onChange={(e) => setThirdPartyMaps(e.target.checked)}
              />
              3rd-Party Map Embeds (Google Maps)
            </label>
          </div>
          <button
            type="button"
            onClick={() => void updateConsent(analytics, thirdPartyMaps)}
            className="rounded-full bg-white px-3.5 py-1 font-bold text-[#9C2220]"
          >
            Save Preferences
          </button>
        </div>
      )}
    </aside>
  );
}
