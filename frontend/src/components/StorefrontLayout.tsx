import React, { useEffect, useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  ArrowUp,
  Clock,
  Leaf,
  Mail,
  Menu,
  MessageCircle,
  Moon,
  Phone,
  Search,
  ShoppingBag,
  Sun,
  User as UserIcon,
  X,
} from 'lucide-react';
import { apiFetch } from '../api/client';
import { useCustomerAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { useStoreInfo, withBrandingVersion } from '../context/StoreContext';
import { useTheme } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import { CookieConsentBanner } from './CookieConsentBanner';
import { FestivalThemeLayer } from './FestivalThemeLayer';
import { MobileInstallButton } from './MobileInstallButton';
import { SpinWheelWidget } from './SpinWheelWidget';
import type { PublicPageMenuItem } from '../types';

const NAV_LINKS = [
  { to: '/', label: 'Home' },
  { to: '/shop', label: 'Shop' },
  { to: '/ingredients', label: 'Ingredients' },
  { to: '/about', label: 'Our Story' },
  { to: '/contact', label: 'Contact' },
];

export function StorefrontLayout({ children }: { children: React.ReactNode }) {
  const { theme, toggleTheme } = useTheme();
  const { customer, logoutCustomer } = useCustomerAuth();
  const { cart } = useCart();
  const { storeInfo } = useStoreInfo();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [newsletterEmail, setNewsletterEmail] = useState('');
  const [newsletterBusy, setNewsletterBusy] = useState(false);
  const [showBackToTop, setShowBackToTop] = useState(false);
  const [countdownLabel, setCountdownLabel] = useState('');
  const [customMenuPages, setCustomMenuPages] = useState<PublicPageMenuItem[]>([]);

  useEffect(() => {
    let alive = true;
    apiFetch<PublicPageMenuItem[]>('/api/v1/public/pages/menu')
      .then((rows) => {
        if (alive && Array.isArray(rows)) setCustomMenuPages(rows);
      })
      .catch(() => null);
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    const onScroll = () => setShowBackToTop(window.scrollY > 360);
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    if (!storeInfo.promo_offer_live || !storeInfo.promo_ends_at) {
      setCountdownLabel('');
      return;
    }
    const updateTimer = () => {
      const diffMs = new Date(storeInfo.promo_ends_at as string).getTime() - Date.now();
      if (Number.isNaN(diffMs) || diffMs <= 0) {
        setCountdownLabel('');
        return;
      }
      const totalSec = Math.floor(diffMs / 1000);
      const d = Math.floor(totalSec / 86400);
      const h = Math.floor((totalSec % 86400) / 3600);
      const m = Math.floor((totalSec % 3600) / 60);
      const s = totalSec % 60;
      const hh = String(h).padStart(2, '0');
      const mm = String(m).padStart(2, '0');
      const ss = String(s).padStart(2, '0');
      setCountdownLabel(d > 0 ? `${d}d ${hh}h ${mm}m left` : `${hh}:${mm}:${ss} left`);
    };
    updateTimer();
    const timer = window.setInterval(updateTimer, 1000);
    return () => window.clearInterval(timer);
  }, [storeInfo.promo_offer_live, storeInfo.promo_ends_at]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchTerm.trim();
    setMobileMenuOpen(false);
    navigate(q ? `/shop?search=${encodeURIComponent(q)}` : '/shop');
  };

  const handleLogout = async () => {
    await logoutCustomer();
    showToast('Signed out successfully.', 'info');
    navigate('/');
  };

  const handleNewsletter = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newsletterEmail.trim()) return;
    setNewsletterBusy(true);
    try {
      await apiFetch('/api/v1/public/newsletter', {
        method: 'POST',
        body: JSON.stringify({ email: newsletterEmail.trim() }),
      });
      setNewsletterEmail('');
      showToast('Subscribed to updates.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Subscription failed.', 'error');
    } finally {
      setNewsletterBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <FestivalThemeLayer />

      <div className="bg-[#9C2220] px-4 py-2 text-xs font-medium tracking-wide text-[#F8F5EB]">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-center gap-x-4 gap-y-1 sm:justify-between sm:px-2 lg:px-4">
          <div className="flex flex-wrap items-center justify-center gap-2">
            {storeInfo.promo_offer_live && Number(storeInfo.promo_offer_percent || 0) > 0 && (
              <span className="rounded-full bg-[#C6A65B] px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-[#9C2220]">
                {Number(storeInfo.promo_offer_percent)}% OFF
              </span>
            )}
            <Link
              to="/shop"
              className="inline-flex items-center gap-2 text-center transition-opacity hover:opacity-90"
            >
              <Leaf className="h-3.5 w-3.5 text-[#C6A65B]" aria-hidden="true" />
              <span>
                {storeInfo.promo_offer_live !== false &&
                storeInfo.promo_banner_enabled &&
                storeInfo.promo_banner_text
                  ? storeInfo.promo_banner_text
                  : 'Discover the goodness of nature with our handmade organic soaps.'}
              </span>
              <span aria-hidden="true" className="text-[#C6A65B]">→</span>
            </Link>
            {countdownLabel && (
              <span className="inline-flex items-center gap-1 rounded-full bg-[#7E1B19] px-2 py-0.5 text-[10px] font-semibold text-[#F8F5EB]/90">
                <Clock className="h-3 w-3 text-[#C6A65B]" aria-hidden="true" />
                {countdownLabel}
              </span>
            )}
          </div>
          {storeInfo.business_phone ? (
            <a
              href={`tel:${(storeInfo.business_phone || '').replace(/[^+\d]/g, '')}`}
              aria-label={`Call Karnatik Organics on ${storeInfo.business_phone}`}
              className="inline-flex items-center gap-1.5 rounded-full bg-[#7E1B19] px-3 py-0.5 text-[11px] font-semibold text-[#F8F5EB] ring-1 ring-[#C6A65B]/45 transition-colors hover:bg-[#6B1715] hover:text-[#FFFDF6]"
            >
              <Phone className="h-3 w-3 text-[#C6A65B]" aria-hidden="true" />
              <span>Call Us: {storeInfo.business_phone}</span>
            </a>
          ) : (
            <span className="hidden sm:inline-block sm:w-36" aria-hidden="true" />
          )}
        </div>
      </div>

      <header className="sticky top-0 z-40 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]/95 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-2 px-3 py-3 sm:gap-2.5 sm:px-6 lg:px-8">
          <Link
            to="/"
            title={`${storeInfo.business_name} — Feel the real. Be the real.`}
            className="flex min-w-0 items-center gap-2 font-serif text-base font-bold sm:shrink-0 sm:gap-2.5 sm:text-xl"
          >
            {storeInfo.logo_url ? (
              <img
                src={withBrandingVersion(storeInfo.logo_url, storeInfo.branding_version)}
                alt={`${storeInfo.business_name} logo`}
                width={40}
                height={40}
                className="h-9 w-9 shrink-0 rounded-full object-contain shadow-sm ring-1 ring-[#C6A65B]/45 sm:h-10 sm:w-10"
              />
            ) : (
              <picture className="h-9 w-9 shrink-0 sm:h-10 sm:w-10">
                <source srcSet="/images/brand/logo.webp" type="image/webp" />
                <img
                  src="/images/brand/logo.png"
                  alt={`${storeInfo.business_name} logo`}
                  width={40}
                  height={40}
                  className="h-9 w-9 rounded-full object-contain shadow-sm ring-1 ring-[#C6A65B]/45 sm:h-10 sm:w-10"
                />
              </picture>
            )}
            <span className="flex min-w-0 flex-col leading-tight">
              <span className="truncate tracking-tight text-[#9C2220] dark:text-[var(--text-primary)]">
                {storeInfo.business_name}
              </span>
              <span className="truncate font-sans text-[10px] font-medium text-[var(--text-muted)] sm:text-[11px]">
                {storeInfo.tagline || 'Feel the real. Be the real.'}
              </span>
            </span>
          </Link>

          <nav aria-label="Primary Navigation" className="hidden items-center gap-4 md:flex lg:gap-5 xl:gap-6">
            {[
              ...NAV_LINKS,
              ...customMenuPages.map((p) => ({ to: `/p/${p.slug}`, label: p.label })),
            ].map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) =>
                  `whitespace-nowrap text-sm font-medium transition-colors ${
                    isActive
                      ? 'font-semibold text-[#9C2220] underline decoration-[#C6A65B] decoration-2 underline-offset-8 dark:text-[var(--brand-primary)]'
                      : 'text-[var(--text-muted)] hover:text-[#9C2220] dark:hover:text-[var(--text-primary)]'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            <form onSubmit={handleSearch} className="relative hidden lg:block">
              <label htmlFor="header-search" className="sr-only">
                Search handmade soaps
              </label>
              <input
                id="header-search"
                type="search"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search soaps..."
                className="w-36 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-primary)] py-1.5 pl-3.5 pr-8 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] transition-all focus:w-44 focus:border-[#9C2220] focus:outline-none xl:w-44"
              />
              <button
                type="submit"
                aria-label="Submit search"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              >
                <Search className="h-3.5 w-3.5" />
              </button>
            </form>

            <button
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
              className="rounded-full border border-[var(--border-subtle)] p-1.5 text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-subtle)] sm:p-2"
            >
              {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <Link
              to="/cart"
              aria-label={`Shopping cart with ${cart.item_count} items`}
              className="relative rounded-full border border-[var(--border-subtle)] p-1.5 text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-subtle)] sm:p-2"
            >
              <ShoppingBag className="h-4 w-4" />
              <span className="absolute -right-1.5 -top-1.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-[#9C2220] px-1 text-[10px] font-bold text-[#FFFDF6] ring-2 ring-[var(--bg-surface)] dark:bg-[var(--brand-primary)] dark:text-slate-950">
                {cart.item_count}
              </span>
            </Link>

            {customer ? (
              <div className="hidden items-center gap-2 sm:flex">
                <Link
                  to="/account"
                  className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] px-3 py-1.5 text-xs font-semibold transition-colors hover:bg-[var(--bg-subtle)]"
                >
                  <UserIcon className="h-3.5 w-3.5" />
                  <span>{customer.full_name.split(' ')[0]}</span>
                </Link>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                >
                  Logout
                </button>
              </div>
            ) : (
              <div className="hidden items-center gap-1.5 sm:flex">
                <Link
                  to="/login"
                  className="rounded-full border border-[var(--border-subtle)] px-3 py-1.5 text-xs font-semibold text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-subtle)]"
                >
                  Login
                </Link>
                <Link
                  to="/register"
                  className="hidden rounded-full border border-[#9C2220]/20 bg-[var(--bg-subtle)] px-3 py-1.5 text-xs font-semibold text-[#9C2220] transition-colors hover:bg-[#e1dbc9] xl:inline-flex dark:text-[var(--text-primary)]"
                >
                  Register
                </Link>
                <Link
                  to="/shop"
                  className="hidden items-center rounded-full bg-[#9C2220] px-4 py-1.5 text-xs font-semibold text-[#FFFDF6] shadow-sm ring-1 ring-[#C6A65B]/40 transition-all hover:bg-[#7E1B19] lg:inline-flex dark:bg-[var(--brand-primary)] dark:text-slate-950"
                >
                  Shop Now
                </Link>
              </div>
            )}

            <button
              type="button"
              aria-label="Toggle mobile menu"
              aria-expanded={mobileMenuOpen}
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              className="rounded-lg border border-[var(--border-subtle)] p-1.5 md:hidden sm:p-2"
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {mobileMenuOpen && (
          <div className="border-t border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-4 md:hidden">
            <form onSubmit={handleSearch} className="relative mb-3">
              <input
                type="search"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search soaps..."
                className="input-field py-2 pl-9"
              />
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
            </form>
            <div className="flex flex-col gap-2">
              {[
                ...NAV_LINKS,
                ...customMenuPages.map((p) => ({ to: `/p/${p.slug}`, label: p.label })),
              ].map((item) => (
                <Link
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileMenuOpen(false)}
                  className="rounded-lg px-3 py-2 text-sm font-medium hover:bg-[var(--bg-subtle)]"
                >
                  {item.label}
                </Link>
              ))}
              {storeInfo.business_phone && (
                <a
                  href={`tel:${(storeInfo.business_phone || '').replace(/[^+\d]/g, '')}`}
                  onClick={() => setMobileMenuOpen(false)}
                  className="mt-1 inline-flex items-center justify-center gap-2 rounded-full bg-[#9C2220] px-4 py-2 text-sm font-semibold text-[#FFFDF6] transition-colors hover:bg-[#7E1B19]"
                >
                  <Phone className="h-4 w-4 text-[#C6A65B]" aria-hidden="true" />
                  <span>Call Us · {storeInfo.business_phone}</span>
                </a>
              )}
              <hr className="my-1 border-[var(--border-subtle)]" />
              {customer ? (
                <>
                  <Link
                    to="/account"
                    onClick={() => setMobileMenuOpen(false)}
                    className="rounded-lg px-3 py-2 text-sm font-semibold hover:bg-[var(--bg-subtle)]"
                  >
                    My Account ({customer.full_name})
                  </Link>
                  <button
                    type="button"
                    onClick={() => {
                      setMobileMenuOpen(false);
                      void handleLogout();
                    }}
                    className="rounded-lg px-3 py-2 text-left text-sm text-[var(--status-danger)] hover:bg-[var(--bg-subtle)]"
                  >
                    Logout
                  </button>
                </>
              ) : (
                <div className="flex gap-2 pt-1">
                  <Link
                    to="/login"
                    onClick={() => setMobileMenuOpen(false)}
                    className="btn-secondary flex-1"
                  >
                    Login
                  </Link>
                  <Link
                    to="/register"
                    onClick={() => setMobileMenuOpen(false)}
                    className="btn-primary flex-1"
                  >
                    Register
                  </Link>
                </div>
              )}
            </div>
          </div>
        )}
      </header>

      <main id="main-content" className="flex-1">
        {children}
      </main>

      <footer className="mt-16 bg-[#9C2220] text-[#F8F5EB] dark:bg-[#591211]">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-14 sm:px-6 md:grid-cols-2 lg:grid-cols-4 lg:px-8">
          <div>
            <div className="flex items-center gap-2.5 font-serif text-lg font-bold text-[#FFFDF6]">
              {storeInfo.logo_url ? (
                <img
                  src={withBrandingVersion(storeInfo.logo_url, storeInfo.branding_version)}
                  alt={`${storeInfo.business_name} logo`}
                  width={44}
                  height={44}
                  className="h-11 w-11 shrink-0 rounded-full object-contain shadow-sm ring-1 ring-[#C6A65B]/45"
                />
              ) : (
                <picture className="h-11 w-11 shrink-0">
                  <source srcSet="/images/brand/logo.webp" type="image/webp" />
                  <img
                    src="/images/brand/logo.png"
                    alt={`${storeInfo.business_name} logo`}
                    width={44}
                    height={44}
                    className="h-11 w-11 rounded-full object-contain shadow-sm ring-1 ring-[#C6A65B]/45"
                  />
                </picture>
              )}
              <span>{storeInfo.business_name}</span>
            </div>
            <p className="mt-2.5 text-xs font-medium tracking-wide text-[#E2B9B8]">
              {storeInfo.tagline || 'Feel the real. Be the real.'}
            </p>
            <p className="mt-3 text-sm leading-relaxed text-[#E4DFCE]">
              Handmade soaps, rooted in nature — crafted in small batches in Karnataka, India.
            </p>
            <div className="mt-5 flex flex-wrap gap-2">
              {storeInfo.business_phone && (
                <a
                  href={`tel:${(storeInfo.business_phone || '').replace(/[^\d+]/g, '')}`}
                  aria-label="Call Karnatik Organics"
                  className="inline-flex h-9 w-9 items-center justify-center rounded-full bg-[#7E1B19] text-[#F8F5EB] ring-1 ring-white/15 transition-colors hover:bg-[#C6A65B] hover:text-[#9C2220]"
                >
                  <Phone className="h-4 w-4" />
                </a>
              )}
              {storeInfo.whatsapp_number && (
                <a
                  href={`https://wa.me/${(storeInfo.whatsapp_number || '').replace(/\D+/g, '')}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label="Chat on WhatsApp"
                  className="inline-flex h-9 w-9 items-center justify-center rounded-full bg-[#7E1B19] text-[#F8F5EB] ring-1 ring-white/15 transition-colors hover:bg-[#C6A65B] hover:text-[#9C2220]"
                >
                  <MessageCircle className="h-4 w-4" />
                </a>
              )}
              {storeInfo.business_email && (
                <a
                  href={`mailto:${storeInfo.business_email}`}
                  aria-label="Email Karnatik Organics"
                  className="inline-flex h-9 w-9 items-center justify-center rounded-full bg-[#7E1B19] text-[#F8F5EB] ring-1 ring-white/15 transition-colors hover:bg-[#C6A65B] hover:text-[#9C2220]"
                >
                  <Mail className="h-4 w-4" />
                </a>
              )}
            </div>
          </div>

          <div>
            <h4 className="font-sans text-xs font-bold uppercase tracking-wider text-[#C6A65B]">
              Quick Links
            </h4>
            <ul className="mt-3.5 space-y-2 text-sm text-[#E4DFCE]">
              <li>
                <Link to="/" className="transition-colors hover:text-[#FFFDF6]">
                  Home
                </Link>
              </li>
              <li>
                <Link to="/shop" className="transition-colors hover:text-[#FFFDF6]">
                  Shop All Soaps
                </Link>
              </li>
              <li>
                <Link to="/ingredients" className="transition-colors hover:text-[#FFFDF6]">
                  Ingredients &amp; Benefits
                </Link>
              </li>
              <li>
                <Link to="/about" className="transition-colors hover:text-[#FFFDF6]">
                  Our Story
                </Link>
              </li>
              <li>
                <Link to="/contact" className="transition-colors hover:text-[#FFFDF6]">
                  Contact Us
                </Link>
              </li>
              {customMenuPages.map((p) => (
                <li key={p.slug}>
                  <Link to={`/p/${p.slug}`} className="transition-colors hover:text-[#FFFDF6]">
                    {p.label}
                  </Link>
                </li>
              ))}
              <li>
                <a href="/sitemap.xml" className="transition-colors hover:text-[#FFFDF6]">
                  Sitemap
                </a>
              </li>
            </ul>
          </div>

          <div>
            <h4 className="font-sans text-xs font-bold uppercase tracking-wider text-[#C6A65B]">
              Customer Support
            </h4>
            <ul className="mt-3.5 space-y-2 text-sm text-[#E4DFCE]">
              <li>
                <Link to="/account" className="transition-colors hover:text-[#FFFDF6]">
                  My Account &amp; Orders
                </Link>
              </li>
              <li>
                <Link to="/account" className="transition-colors hover:text-[#FFFDF6]">
                  Track Delivery
                </Link>
              </li>
              <li>
                <Link to="/cart" className="transition-colors hover:text-[#FFFDF6]">
                  Shopping Cart
                </Link>
              </li>
              <li>
                <Link to="/terms" className="transition-colors hover:text-[#FFFDF6]">
                  Terms &amp; Conditions
                </Link>
              </li>
              <li>
                <Link to="/privacy" className="transition-colors hover:text-[#FFFDF6]">
                  Privacy Policy
                </Link>
              </li>
              <li>
                <Link to="/refund-policy" className="transition-colors hover:text-[#FFFDF6]">
                  Refund &amp; Cancellation Policy
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h4 className="font-sans text-xs font-bold uppercase tracking-wider text-[#C6A65B]">
              Contact &amp; Updates
            </h4>
            <div className="mt-3.5 space-y-1.5 text-sm text-[#E4DFCE]">
              <p>{storeInfo.business_address || 'Karnataka, India'}</p>
              {storeInfo.business_email && (
                <p>
                  Email:{' '}
                  <a href={`mailto:${storeInfo.business_email}`} className="underline hover:text-white">
                    {storeInfo.business_email}
                  </a>
                </p>
              )}
              {storeInfo.business_phone && <p>Phone: {storeInfo.business_phone}</p>}
              {!storeInfo.business_email && !storeInfo.business_phone && (
                <p className="text-xs italic text-[#E2B9B8]">
                  Configure verified email &amp; phone in Admin Settings.
                </p>
              )}
            </div>

            {storeInfo.newsletter_enabled && (
              <form onSubmit={handleNewsletter} className="mt-5">
                <label htmlFor="footer-newsletter" className="block text-xs font-semibold text-[#FFFDF6]">
                  Subscribe to our Newsletter
                </label>
                <div className="mt-2 flex overflow-hidden rounded-full border border-white/15">
                  <input
                    id="footer-newsletter"
                    type="email"
                    required
                    value={newsletterEmail}
                    onChange={(e) => setNewsletterEmail(e.target.value)}
                    placeholder="Enter your email"
                    className="w-full bg-[#FFFDF6] px-3.5 py-2 text-xs text-[#261313] placeholder:text-slate-500 focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={newsletterBusy}
                    className="shrink-0 bg-[#C6A65B] px-4 py-2 text-xs font-bold text-[#9C2220] transition-colors hover:bg-[#d6b76c] disabled:opacity-60"
                  >
                    Subscribe
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>

        <div className="border-t border-white/15 px-4 py-4 text-xs text-[#E2B9B8]">
          <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-2 sm:flex-row sm:px-2">
            <div>
              © {new Date().getFullYear()} {storeInfo.business_name}. Original brand photography &amp;
              handmade soap formulations.
            </div>
            <div className="inline-flex items-center gap-1.5 text-[#E4DFCE]">
              <span>Nature&apos;s care. Always.</span>
              <Leaf className="h-3.5 w-3.5 text-[#C6A65B]" aria-hidden="true" />
            </div>
          </div>
        </div>
      </footer>

      {showBackToTop && (
        <button
          type="button"
          aria-label="Back to top"
          onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
          style={{ bottom: 'calc(1.25rem + env(safe-area-inset-bottom, 0px))' }}
          className="ko-float-bottom no-print fixed left-5 z-40 flex h-10 w-10 items-center justify-center rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] shadow-md hover:bg-[var(--bg-subtle)]"
        >
          <ArrowUp className="h-4 w-4" />
        </button>
      )}
      {storeInfo.business_phone && (
        <a
          href={`tel:${(storeInfo.business_phone || '').replace(/[^+\d]/g, '')}`}
          aria-label={`Call Karnatik Organics on ${storeInfo.business_phone}`}
          title={`Call Us: ${storeInfo.business_phone}`}
          style={{ bottom: 'calc(1.25rem + env(safe-area-inset-bottom, 0px))' }}
          className="ko-float-bottom no-print fixed right-5 z-40 inline-flex items-center gap-2 rounded-full bg-[#9C2220] px-4 py-2.5 text-xs font-semibold text-[#FFFDF6] shadow-lg ring-1 ring-[#C6A65B]/60 transition-transform hover:-translate-y-0.5 hover:bg-[#7E1B19]"
        >
          <Phone className="h-4 w-4 text-[#C6A65B]" aria-hidden="true" />
          <span>Call Us</span>
        </a>
      )}
      <CookieConsentBanner />
      <SpinWheelWidget />
      <MobileInstallButton />
    </div>
  );
}
