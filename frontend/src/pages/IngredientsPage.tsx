import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Leaf } from 'lucide-react';
import { apiFetch } from '../api/client';
import { Accordion } from '../components/Accordion';
import { SEOHead } from '../components/SEOHead';
import type { IngredientEntry, ProductSummary } from '../types';

const INGREDIENT_FAQS = [
  {
    question: 'Why do some products show sample placeholder text?',
    answer:
      'Until the store administrator enters the final verified batch formulation details via /admin/products, sample placeholders are clearly flagged rather than displaying guessed ingredients or unverified claims.',
  },
  {
    question: 'Do you perform patch-test guidance?',
    answer:
      'Yes, as with any scented or botanical skincare bar, we recommend testing on a small skin patch before full daily use, especially for sensitive skin.',
  },
  {
    question: 'Are medical or therapeutic claims made for these soaps?',
    answer:
      'No. Karnatik Organics soaps are cosmetic cleansing bars and we never publish unverified medical claims.',
  },
];

export function IngredientsPage() {
  const [products, setProducts] = useState<ProductSummary[]>([]);
  const [highlights, setHighlights] = useState<IngredientEntry[]>([]);

  useEffect(() => {
    apiFetch<ProductSummary[]>('/api/v1/products')
      .then(setProducts)
      .catch(() => setProducts([]));
    apiFetch<IngredientEntry[]>('/api/v1/public/ingredients')
      .then((rows) => setHighlights(Array.isArray(rows) ? rows : []))
      .catch(() => setHighlights([]));
  }, []);

  return (
    <>
      <SEOHead
        title="Ingredients & Benefits"
        description="Inspect product-specific ingredients, verified formulation notes, and soap care guidance for every Karnatik Organics bar."
        canonicalPath="/ingredients"
      />

      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="max-w-3xl">
          <p className="text-xs font-bold uppercase tracking-widest text-[var(--accent-earth)]">
            Formulation Transparency
          </p>
          <h1 className="mt-1 text-4xl font-bold">
            Thoughtfully Chosen Ingredients for Healthy, Nourished Skin
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-[var(--text-muted)] sm:text-base">
            Every soap is crafted with purposeful, skin-loving ingredients—never premade soap bases,
            and free from parabens and sulfates. Verified product breakdowns are pulled live from
            the catalogue maintained by our team, while pending entries remain clearly labelled.
          </p>
        </div>

        {highlights.length > 0 && (
          <section className="mt-10" aria-labelledby="key-ingredients-heading">
            <h2 id="key-ingredients-heading" className="text-2xl font-bold">
              Key Natural Ingredients
            </h2>
            <div className="mt-5 grid gap-6 md:grid-cols-2">
              {highlights.map((entry) => (
                <article key={entry.id} className="card-surface p-6">
                  <div className="flex items-center gap-2">
                    <Leaf className="h-4 w-4 text-[var(--brand-primary)]" />
                    <h3 className="text-xl font-bold">{entry.title}</h3>
                  </div>
                  {entry.subtitle && (
                    <p className="mt-1 text-xs font-semibold uppercase tracking-wider text-[var(--accent-earth)]">
                      {entry.subtitle}
                    </p>
                  )}
                  <p className="mt-3 text-sm text-[var(--text-primary)]">{entry.description}</p>
                  {entry.benefits && (
                    <p className="mt-2 text-xs text-[var(--text-muted)]">
                      <strong>Benefits:</strong> {entry.benefits}
                    </p>
                  )}
                </article>
              ))}
            </div>
          </section>
        )}

        <div className="mt-10 grid gap-6 md:grid-cols-2">
          {products.map((prod) => (
            <article key={prod.id} className="card-surface p-6">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Leaf className="h-4 w-4 text-[var(--brand-primary)]" />
                  <h2 className="text-xl font-bold">{prod.name}</h2>
                </div>
                <span className="text-xs font-medium text-[var(--text-muted)]">
                  {prod.weight_grams}g
                </span>
              </div>
              {prod.is_placeholder_data && (
                <span className="mt-2 inline-block rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 dark:bg-amber-950 dark:text-amber-200">
                  Contains Placeholder Fields — Admin Editable
                </span>
              )}
              <p className="mt-3 text-xs font-bold uppercase tracking-wider text-[var(--accent-earth)]">
                Product Ingredients
              </p>
              <p className="mt-1 text-sm text-[var(--text-primary)]">{prod.ingredients}</p>
              <Link
                to={`/products/${prod.slug}`}
                className="mt-4 inline-block text-xs font-semibold text-[var(--brand-primary)] hover:underline"
              >
                View full usage &amp; storage guide →
              </Link>
            </article>
          ))}
        </div>

        <section className="mt-14 max-w-4xl">
          <h2 className="text-2xl font-bold">Ingredient &amp; Usage FAQ</h2>
          <div className="mt-5">
            <Accordion items={INGREDIENT_FAQS} />
          </div>
        </section>
      </div>
    </>
  );
}
