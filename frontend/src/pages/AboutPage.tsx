import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Award, ChevronRight, Compass, Heart, Sprout } from 'lucide-react';
import { apiFetch } from '../api/client';
import { SEOHead } from '../components/SEOHead';
import { QualityBadgesStrip } from '../components/QualityBadgesStrip';
import { useStoreInfo } from '../context/StoreContext';
import type { StorySection } from '../types';

export function AboutPage() {
  const { storeInfo } = useStoreInfo();
  const [extraSections, setExtraSections] = useState<StorySection[]>([]);

  useEffect(() => {
    apiFetch<StorySection[]>('/api/v1/public/story-sections')
      .then((rows) => setExtraSections(Array.isArray(rows) ? rows : []))
      .catch(() => setExtraSections([]));
  }, []);
  const storyHeading = storeInfo.our_story_heading?.trim() || 'Made slowly. Chosen thoughtfully.';
  const storyParagraphs = storeInfo.our_story_body?.trim()
    ? storeInfo.our_story_body.trim().split(/\n\s*\n/).filter(Boolean)
    : [
        'Every formula is created with a clear purpose—from gentle cleansing and oil balance to softness and everyday nourishment. We do not use premade soap bases. Instead, we work from the oils and ingredients themselves so each bar reflects the care behind it.',
        'Our first collection features distinctive soaps including Coconut Radiance, Lemon Fresh, Lavender Meadow, Marine Green, and French Rose. Each one brings together a different blend of botanical ingredients for a simple, grounded cleansing ritual.',
        'This is only the beginning. As Karnatik Organics grows, we will continue creating purposeful products made with transparency, care and respect for the skin.',
      ];
  const missionText =
    storeInfo.our_story_mission?.trim() ||
    'To craft thoughtful, small-batch handmade soaps and present clear ingredient, weight, and care details so customers know exactly what they bring into their daily routine.';
  const visionText =
    storeInfo.our_story_vision?.trim() ||
    'To grow an enduring Karnataka skincare brand rooted in local craftsmanship, fair pricing, and transparent self-reliant operations without exaggerated claims.';
  return (
    <>
      <SEOHead
        title="Our Story | Karnatik Organics"
        description="Our roots in Karnataka: learn how Karnatik Organics handcrafts small-batch soaps from oils, butters, clays, and botanical ingredients."
        canonicalPath="/about"
      />

      <div className="mx-auto max-w-5xl px-4 py-12 sm:px-6 lg:px-8">
        <nav aria-label="Breadcrumb" className="mb-4 flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
          <Link to="/" className="hover:text-[var(--text-primary)]">
            Home
          </Link>
          <ChevronRight className="h-3.5 w-3.5" />
          <span className="font-semibold text-[var(--text-primary)]">Our Story</span>
        </nav>

        <div className="max-w-3xl">
          <p className="text-xs font-bold uppercase tracking-widest text-[var(--accent-earth)]">
            Our Story · Feel the real. Be the real.
          </p>
          <h1 className="mt-1 text-4xl font-bold">Our roots.</h1>
          <p className="mt-4 text-base leading-relaxed text-[var(--text-muted)]">
            Karnatik Organics began with a simple belief: everyday skincare should feel honest,
            gentle and close to nature. We make our soaps by hand in small batches using
            thoughtfully selected oils, butters, clays and botanical ingredients.
          </p>
        </div>

        <section className="card-surface mt-10 p-6 sm:p-8">
          <h2 className="text-2xl font-bold">{storyHeading}</h2>
          <div className="mt-4 space-y-4 text-sm leading-relaxed text-[var(--text-muted)] sm:text-base">
            {storyParagraphs.map((para, idx) => (
              <p key={idx}>{para}</p>
            ))}
          </div>
        </section>

        <div className="mt-10 grid gap-6 md:grid-cols-2">
          <div className="card-surface p-6">
            <h2 className="text-2xl font-bold">Our Mission</h2>
            <p className="mt-3 text-sm leading-relaxed text-[var(--text-muted)]">{missionText}</p>
          </div>
          <div className="card-surface p-6">
            <h2 className="text-2xl font-bold">Our Vision</h2>
            <p className="mt-3 text-sm leading-relaxed text-[var(--text-muted)]">{visionText}</p>
          </div>
        </div>

        {extraSections.length > 0 && (
          <section className="mt-10 space-y-6" aria-label="More from Our Story">
            {extraSections.map((sec) => (
              <article key={sec.id} className="card-surface p-6 sm:p-8">
                {sec.tag && (
                  <p className="text-xs font-bold uppercase tracking-widest text-[var(--accent-earth)]">
                    {sec.tag}
                  </p>
                )}
                <h2 className="mt-1 text-2xl font-bold">{sec.title}</h2>
                <div className="mt-3 whitespace-pre-line text-sm leading-relaxed text-[var(--text-muted)] sm:text-base">
                  {sec.body}
                </div>
              </article>
            ))}
          </section>
        )}

        <section className="mt-12">
          <h2 className="text-2xl font-bold">Handmade Soap Production Philosophy</h2>
          <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                step: '01',
                title: 'Real Oils & Clays',
                desc: 'Thoughtfully selected cold-pressed oils, rich butters, mineral clays, and slow-infused botanicals—never premade bases.',
              },
              {
                step: '02',
                title: 'Small-Batch Control',
                desc: 'Made in small batches with careful quality control rather than mass industrial runs.',
              },
              {
                step: '03',
                title: 'Clean & Gentle Formulation',
                desc: 'Free from parabens and sulfates, formulated for gentle cleansing that supports soft, nourished-feeling skin.',
              },
              {
                step: '04',
                title: 'Hand-Inspected 100g Packing',
                desc: 'Every 100g bar is cured, labelled with its suited skin type, and packed cleanly for dispatch.',
              },
            ].map((item) => (
              <div key={item.step} className="card-surface p-5">
                <span className="font-serif text-2xl font-bold text-[var(--brand-primary)]">
                  {item.step}
                </span>
                <h3 className="mt-2 text-lg font-bold">{item.title}</h3>
                <p className="mt-2 text-sm text-[var(--text-muted)]">{item.desc}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="mt-12">
          <h2 className="text-2xl font-bold">Brand Values</h2>
          <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { Icon: Sprout, title: 'Ingredient Honesty', text: 'Real oils and butters—never premade soap bases.' },
              { Icon: Heart, title: 'Craft & Care', text: 'Respect for traditional handmade soap discipline.' },
              { Icon: Compass, title: 'Local Roots', text: 'Owned and operated directly from Karnataka.' },
              { Icon: Award, title: 'Customer Trust', text: 'Direct accountability on quality and delivery.' },
            ].map(({ Icon, title, text }) => (
              <div key={title} className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/50 p-5">
                <Icon className="h-5 w-5 text-[var(--brand-primary)]" />
                <h3 className="mt-3 text-base font-bold">{title}</h3>
                <p className="mt-1 text-sm text-[var(--text-muted)]">{text}</p>
              </div>
            ))}
          </div>
        </section>

        <section aria-label="Product Quality Standards" className="mt-12">
          <QualityBadgesStrip />
        </section>

        <div className="mt-12 flex flex-wrap gap-3">
          <Link to="/shop" className="btn-primary">
            Explore Our Soaps
          </Link>
          <Link to="/contact" className="btn-secondary">
            Get in Touch
          </Link>
        </div>
      </div>
    </>
  );
}
