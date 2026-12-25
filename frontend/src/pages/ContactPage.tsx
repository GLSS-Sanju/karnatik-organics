import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, Mail, MapPin, MessageCircle, Phone } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useCookieConsent } from '../components/CookieConsentBanner';
import { SEOHead } from '../components/SEOHead';
import { useStoreInfo } from '../context/StoreContext';
import { useToast } from '../context/ToastContext';

export function ContactPage() {
  const { storeInfo } = useStoreInfo();
  const { showToast } = useToast();
  const { consent, updateConsent } = useCookieConsent();

  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const fullName = `${firstName.trim()} ${lastName.trim()}`.trim();
      await apiFetch('/api/v1/public/contact', {
        method: 'POST',
        body: JSON.stringify({
          name: fullName,
          email: email.trim(),
          phone: phone.trim() || null,
          subject: subject.trim(),
          message: message.trim(),
        }),
      });
      setSubmitted(true);
      setFirstName('');
      setLastName('');
      setEmail('');
      setPhone('');
      setSubject('');
      setMessage('');
      showToast('Message sent successfully.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to send message.', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const whatsappDigits = storeInfo.whatsapp_number.replace(/\D+/g, '');

  return (
    <>
      <SEOHead
        title="Contact Us"
        description="Contact Karnatik Organics in Shivamogga, Karnataka for questions about our handmade soaps, ingredients, or existing orders."
        canonicalPath="/contact"
      />

      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:px-8">
        <nav aria-label="Breadcrumb" className="mb-4 flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
          <Link to="/" className="hover:text-[var(--text-primary)]">
            Home
          </Link>
          <ChevronRight className="h-3.5 w-3.5" />
          <span className="font-semibold text-[var(--text-primary)]">Contact Us</span>
        </nav>

        <div className="max-w-2xl">
          <p className="text-xs font-bold uppercase tracking-widest text-[var(--accent-earth)]">
            Contact Us
          </p>
          <h1 className="mt-1 text-4xl font-bold">Let&rsquo;s make your ritual easier.</h1>
          <p className="mt-3 text-sm leading-relaxed text-[var(--text-muted)] sm:text-base">
            Questions about a bar, an ingredient or an existing order? We&rsquo;re here to help you
            find the right fit for your everyday ritual. For order support, please include your order
            number.
          </p>
        </div>

        <div className="mt-10 grid gap-8 lg:grid-cols-5">
          <div className="space-y-4 lg:col-span-2">
            <div className="card-surface space-y-5 p-6">
              <div className="flex items-start gap-3">
                <Phone className="mt-0.5 h-5 w-5 shrink-0 text-[var(--brand-primary)]" />
                <div>
                  <h2 className="font-sans text-sm font-bold">Phone</h2>
                  {storeInfo.business_phone ? (
                    <a
                      href={`tel:${storeInfo.business_phone.replace(/[^\d+]/g, '')}`}
                      className="text-sm text-[var(--text-muted)] hover:text-[var(--brand-primary)]"
                    >
                      {storeInfo.business_phone}
                    </a>
                  ) : (
                    <p className="text-sm text-[var(--text-muted)]">
                      Configure verified phone in Admin Settings
                    </p>
                  )}
                </div>
              </div>

              <div className="flex items-start gap-3">
                <MessageCircle className="mt-0.5 h-5 w-5 shrink-0 text-[var(--brand-primary)]" />
                <div>
                  <h2 className="font-sans text-sm font-bold">WhatsApp</h2>
                  <p className="text-sm text-[var(--text-muted)]">
                    {storeInfo.whatsapp_number || storeInfo.business_phone || 'Not configured'}
                  </p>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <Mail className="mt-0.5 h-5 w-5 shrink-0 text-[var(--brand-primary)]" />
                <div>
                  <h2 className="font-sans text-sm font-bold">Email</h2>
                  {storeInfo.business_email ? (
                    <a
                      href={`mailto:${storeInfo.business_email}`}
                      className="break-all text-sm text-[var(--text-muted)] hover:text-[var(--brand-primary)]"
                    >
                      {storeInfo.business_email}
                    </a>
                  ) : (
                    <p className="text-sm text-[var(--text-muted)]">
                      Configure verified email in Admin Settings
                    </p>
                  )}
                </div>
              </div>

              <div className="flex items-start gap-3">
                <MapPin className="mt-0.5 h-5 w-5 shrink-0 text-[var(--brand-primary)]" />
                <div>
                  <h2 className="font-sans text-sm font-bold">Address</h2>
                  <p className="text-sm leading-relaxed text-[var(--text-muted)]">
                    {storeInfo.business_address || 'Karnataka, India'}
                  </p>
                </div>
              </div>

              {whatsappDigits && (
                <a
                  href={`https://wa.me/${whatsappDigits}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn-secondary w-full"
                >
                  <MessageCircle className="h-4 w-4" />
                  Chat on WhatsApp
                </a>
              )}
            </div>

            {storeInfo.google_maps_embed_url && (
              <div className="card-surface overflow-hidden">
                {consent?.thirdPartyMaps ? (
                  <iframe
                    title="Karnatik Organics Location Map"
                    src={storeInfo.google_maps_embed_url}
                    className="h-60 w-full border-0"
                    loading="lazy"
                    referrerPolicy="no-referrer-when-downgrade"
                  />
                ) : (
                  <div className="p-5 text-center text-xs text-[var(--text-muted)]">
                    <p className="font-semibold text-[var(--text-primary)]">
                      3rd-Party Google Maps Embed Paused
                    </p>
                    <p className="mt-1">
                      Grant consent below to load the external interactive Google Map for Shivamogga.
                    </p>
                    <button
                      type="button"
                      onClick={() => void updateConsent(Boolean(consent?.analytics), true)}
                      className="btn-secondary mt-3 px-4 py-1.5 text-xs"
                    >
                      Allow &amp; Load Map
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="card-surface p-6 sm:p-8 lg:col-span-3">
            <h2 className="text-2xl font-bold">Send us a message</h2>
            {submitted && (
              <div className="mt-4 rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-200">
                Thank you. Your inquiry has been logged and our team will respond soon.
              </div>
            )}
            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="contact-first-name" className="block text-xs font-semibold">
                    First Name <span className="text-red-600">*</span>
                  </label>
                  <input
                    id="contact-first-name"
                    type="text"
                    required
                    minLength={1}
                    value={firstName}
                    onChange={(e) => setFirstName(e.target.value)}
                    className="input-field mt-1"
                  />
                </div>
                <div>
                  <label htmlFor="contact-last-name" className="block text-xs font-semibold">
                    Last Name <span className="text-red-600">*</span>
                  </label>
                  <input
                    id="contact-last-name"
                    type="text"
                    required
                    minLength={1}
                    value={lastName}
                    onChange={(e) => setLastName(e.target.value)}
                    className="input-field mt-1"
                  />
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="contact-email" className="block text-xs font-semibold">
                    Email Address <span className="text-red-600">*</span>
                  </label>
                  <input
                    id="contact-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="input-field mt-1"
                  />
                </div>
                <div>
                  <label htmlFor="contact-phone" className="block text-xs font-semibold">
                    Phone / Mobile (Optional)
                  </label>
                  <input
                    id="contact-phone"
                    type="tel"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    className="input-field mt-1"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="contact-subject" className="block text-xs font-semibold">
                  Subject <span className="text-red-600">*</span>
                </label>
                <input
                  id="contact-subject"
                  type="text"
                  required
                  minLength={3}
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  className="input-field mt-1"
                />
              </div>

              <div>
                <label htmlFor="contact-message" className="block text-xs font-semibold">
                  Comments / Questions <span className="text-red-600">*</span>
                </label>
                <textarea
                  id="contact-message"
                  required
                  minLength={10}
                  rows={5}
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  className="input-field mt-1"
                />
              </div>

              <button type="submit" disabled={submitting} className="btn-primary">
                {submitting ? 'Sending...' : 'Send Message'}
              </button>
            </form>
          </div>
        </div>
      </div>
    </>
  );
}
