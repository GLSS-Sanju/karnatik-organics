import { Helmet } from 'react-helmet-async';

interface SEOHeadProps {
  title: string;
  description: string;
  canonicalPath?: string;
  ogType?: string;
  ogImage?: string;
  structuredData?: Record<string, unknown> | Array<Record<string, unknown>>;
  noIndex?: boolean;
}

export function SEOHead({
  title,
  description,
  canonicalPath = '/',
  ogType = 'website',
  ogImage = '/images/products/collection-banner.png',
  structuredData,
  noIndex = false,
}: SEOHeadProps) {
  const origin =
    typeof window !== 'undefined' && window.location?.origin
      ? window.location.origin
      : 'http://localhost:5173';
  const canonicalUrl = `${origin}${canonicalPath}`;
  const fullImage = ogImage.startsWith('http') ? ogImage : `${origin}${ogImage}`;
  const fullTitle = title.includes('Karnatik Organics')
    ? title
    : `${title} | Karnatik Organics`;

  return (
    <Helmet>
      <title>{fullTitle}</title>
      <meta name="description" content={description} />
      <link rel="canonical" href={canonicalUrl} />
      {noIndex && <meta name="robots" content="noindex, nofollow" />}
      <meta property="og:title" content={fullTitle} />
      <meta property="og:description" content={description} />
      <meta property="og:type" content={ogType} />
      <meta property="og:url" content={canonicalUrl} />
      <meta property="og:image" content={fullImage} />
      <meta property="og:site_name" content="Karnatik Organics" />
      {structuredData && (
        <script type="application/ld+json">{JSON.stringify(structuredData)}</script>
      )}
    </Helmet>
  );
}
