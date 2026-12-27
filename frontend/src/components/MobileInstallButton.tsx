import { useEffect, useState } from 'react';
import { Download, Share, X } from 'lucide-react';

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
}

function detectMobileDevice(): { isMobile: boolean; isIos: boolean; isStandalone: boolean } {
  if (typeof window === 'undefined') {
    return { isMobile: false, isIos: false, isStandalone: false };
  }
  const ua = window.navigator.userAgent || '';
  const isIpadOs = /Macintosh/i.test(ua) && (window.navigator.maxTouchPoints || 0) > 1;
  const isIos = /iPhone|iPad|iPod/i.test(ua) || isIpadOs;
  const isAndroid = /Android/i.test(ua);
  const isCoarsePointer = window.matchMedia?.('(pointer: coarse)').matches ?? false;
  const isStandalone =
    window.matchMedia?.('(display-mode: standalone)').matches ||
    (window.navigator as Navigator & { standalone?: boolean }).standalone === true;
  // Strictly show ONLY on mobile/tablet touch devices (never on laptops/desktops)
  const isMobile = isIos || isAndroid || (isCoarsePointer && window.innerWidth <= 1024);
  return { isMobile, isIos, isStandalone };
}

export function MobileInstallButton() {
  const [deferredPrompt, setDeferredPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [iosGuideOpen, setIosGuideOpen] = useState(false);
  const [device, setDevice] = useState(() => detectMobileDevice());

  useEffect(() => {
    const detected = detectMobileDevice();
    setDevice(detected);
    if (!detected.isMobile || detected.isStandalone) return;
    const onPrompt = (e: Event) => {
      e.preventDefault();
      setDeferredPrompt(e as BeforeInstallPromptEvent);
    };
    const onInstalled = () => {
      setDeferredPrompt(null);
      setDevice((prev) => ({ ...prev, isStandalone: true }));
    };
    window.addEventListener('beforeinstallprompt', onPrompt);
    window.addEventListener('appinstalled', onInstalled);
    return () => {
      window.removeEventListener('beforeinstallprompt', onPrompt);
      window.removeEventListener('appinstalled', onInstalled);
    };
  }, []);

  // Hidden on laptops/desktops or when already installed as a home-screen app
  if (!device.isMobile || device.isStandalone) return null;
  // On Android/Chrome mobile show only when install prompt is available; on iOS always show steps trigger
  if (!device.isIos && !deferredPrompt) return null;

  const handleClick = async () => {
    if (device.isIos) {
      setIosGuideOpen(true);
      return;
    }
    if (!deferredPrompt) return;
    await deferredPrompt.prompt();
    const choice = await deferredPrompt.userChoice;
    if (choice.outcome === 'accepted') {
      setDeferredPrompt(null);
    }
  };

  return (
    <>
      <button
        type="button"
        onClick={() => void handleClick()}
        aria-label="Install Karnatik Organics app on phone"
        style={{ bottom: 'calc(5rem + env(safe-area-inset-bottom, 0px))' }}
        className="ko-float-bottom no-print fixed right-4 z-40 inline-flex items-center gap-1.5 rounded-full border border-[#C6A65B]/70 bg-[#9C2220] px-3.5 py-2 text-[11px] font-bold text-[#FFFDF6] shadow-lg lg:hidden"
      >
        <Download className="h-3.5 w-3.5 text-[#C6A65B]" aria-hidden="true" />
        <span>Install App</span>
      </button>

      {iosGuideOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Install on iPhone"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 md:hidden"
        >
          <div className="card-surface relative w-full max-w-xs p-5 text-sm">
            <button
              type="button"
              onClick={() => setIosGuideOpen(false)}
              aria-label="Close install steps"
              className="absolute right-3 top-3 rounded-full border border-[var(--border-subtle)] p-1"
            >
              <X className="h-4 w-4" />
            </button>
            <h3 className="font-serif text-lg font-bold">Add to Home Screen</h3>
            <ol className="mt-3 list-decimal space-y-2 pl-5 text-xs text-[var(--text-muted)]">
              <li>
                Tap the <Share className="inline h-3.5 w-3.5 align-text-bottom" /> <strong>Share</strong> icon in Safari.
              </li>
              <li>
                Scroll down and tap <strong>Add to Home Screen</strong>.
              </li>
              <li>
                Tap <strong>Add</strong> to keep Karnatik Organics on your phone.
              </li>
            </ol>
          </div>
        </div>
      )}
    </>
  );
}
