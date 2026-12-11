import { Link } from 'react-router-dom';
import { SEOHead } from '../components/SEOHead';

export function NotFoundPage() {
  return (
    <>
      <SEOHead
        title="Page Not Found"
        description="The page you requested could not be found."
        canonicalPath="/404"
        noIndex
      />
      <div className="mx-auto max-w-2xl px-4 py-20 text-center">
        <p className="font-serif text-6xl font-bold text-[var(--brand-primary)]">404</p>
        <h1 className="mt-3 text-3xl font-bold">Page Not Found</h1>
        <p className="mt-2 text-sm text-[var(--text-muted)]">
          The page you are looking for does not exist or may have moved.
        </p>
        <div className="mt-7 flex justify-center gap-3">
          <Link to="/" className="btn-primary">
            Go Home
          </Link>
          <Link to="/shop" className="btn-secondary">
            Shop Soaps
          </Link>
        </div>
      </div>
    </>
  );
}
