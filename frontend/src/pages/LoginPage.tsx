import { Link, useSearchParams } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';
import { CustomerLoginCard } from '../components/CustomerLoginCard';
import { SEOHead } from '../components/SEOHead';

function safeRedirectTarget(raw: string | null): string {
  if (!raw || !raw.startsWith('/') || raw.startsWith('//')) return '/account';
  return raw;
}

export function LoginPage() {
  const [params] = useSearchParams();
  const nextTarget = safeRedirectTarget(params.get('next'));

  return (
    <>
      <SEOHead
        title="Customer Login"
        description="Sign in to your Karnatik Organics customer account to manage orders and track deliveries."
        canonicalPath="/login"
        noIndex
      />

      <div className="mx-auto max-w-md px-4 py-12 sm:px-6">
        <nav aria-label="Breadcrumb" className="mb-4 flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
          <Link to="/" className="hover:text-[var(--text-primary)]">
            Home
          </Link>
          <ChevronRight className="h-3.5 w-3.5" />
          <span className="font-semibold text-[var(--text-primary)]">Login</span>
        </nav>

        <CustomerLoginCard redirectTo={nextTarget} />
      </div>
    </>
  );
}
