import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { apiFetch } from '../api/client';
import { PageBlockRenderer } from '../components/PageBlockRenderer';
import { SEOHead } from '../components/SEOHead';
import type { PublicCustomPage } from '../types';

export function CustomPage() {
  const { slug } = useParams<{ slug: string }>();
  const [page, setPage] = useState<PublicCustomPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    if (!slug) return;
    let alive = true;
    setLoading(true);
    setNotFound(false);
    apiFetch<PublicCustomPage>(`/api/v1/public/pages/${encodeURIComponent(slug)}`)
      .then((res) => {
        if (alive) setPage(res);
      })
      .catch(() => {
        if (alive) setNotFound(true);
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [slug]);

  if (loading) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 text-center text-sm text-[var(--text-muted)]">
        Loading page...
      </div>
    );
  }

  if (notFound || !page) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-20 text-center">
        <SEOHead title="Page Not Found" description="This page could not be found." noIndex />
        <h1 className="font-serif text-3xl font-bold">Page Not Found</h1>
        <p className="mt-2 text-sm text-[var(--text-muted)]">
          This page may be a draft or has been removed.
        </p>
        <Link to="/" className="btn-primary mt-6 inline-flex">
          Back to Home
        </Link>
      </div>
    );
  }

  return (
    <div>
      <SEOHead
        title={page.seo_title || page.title}
        description={page.seo_description || `${page.title} — Karnatik Organics`}
        canonicalPath={`/p/${page.slug}`}
      />
      <PageBlockRenderer blocks={page.blocks} />
    </div>
  );
}
