import { Helmet } from 'react-helmet-async';

const DEFAULT_OG_IMAGE = '/images/brand/og-preview.jpg';
const DEFAULT_OG_ALT =
  'Karnatik Organics handmade soap collection crafted in small batches in Karnataka, India';

interface SEOHeadProps {
  title: string;
  description: string;
  canonicalPath?: string;
  ogType?: string;
  ogImage?: string;
  ogImageAlt?: string;
  structuredData?: Record<string, unknown> | Array<Record<string, unknown>>;
  noIndex?: boolean;
}

export function SEOHead({
  title,
  description,
  canonicalPath = '/',
  ogType = 'website',
  ogImage = DEFAULT_OG_IMAGE,
  ogImageAlt = DEFAULT_OG_ALT,
  structuredData,
  noIndex = false,
}: SEOHeadProps) {
  const origin =
    typeof window !== 'undefined' && window.location?.origin
      ? window.location.origin
      : 'https://karnatik-organics-s1ql.vercel.app';
  const normalizedPath = canonicalPath.startsWith('/') ? canonicalPath : `/${canonicalPath}`;
  const canonicalUrl = `${origin}${normalizedPath}`;
  const fullImage = ogImage.startsWith('http')
    ? ogImage
    : `${origin}${ogImage.startsWith('/') ? ogImage : `/${ogImage}`}`;
  const isDefaultBanner = ogImage === DEFAULT_OG_IMAGE;
  const fullTitle = title.includes('Karnatik Organics')
    ? title
    : `${title} | Karnatik Organics`;

  return (
    <Helmet>
      <title>{fullTitle}</title>
      <meta name="description" content={description} />
      <link rel="canonical" href={canonicalUrl} />
      <meta name="robots" content={noIndex ? 'noindex, nofollow' : 'index, follow'} />
      <meta property="og:title" content={fullTitle} />
      <meta property="og:description" content={description} />
      <meta property="og:type" content={ogType} />
      <meta property="og:url" content={canonicalUrl} />
      <meta property="og:locale" content="en_IN" />
      <meta property="og:site_name" content="Karnatik Organics" />
      <meta property="og:image" content={fullImage} />
      <meta property="og:image:alt" content={ogImageAlt} />
      {isDefaultBanner && <meta property="og:image:width" content="1200" />}
      {isDefaultBanner && <meta property="og:image:height" content="630" />}
      <meta name="twitter:card" content="summary_large_image" />
      <meta name="twitter:title" content={fullTitle} />
      <meta name="twitter:description" content={description} />
      <meta name="twitter:image" content={fullImage} />
      <meta name="twitter:image:alt" content={ogImageAlt} />
      {structuredData && (
        <script type="application/ld+json">{JSON.stringify(structuredData)}</script>
      )}
    </Helmet>
  );
}
