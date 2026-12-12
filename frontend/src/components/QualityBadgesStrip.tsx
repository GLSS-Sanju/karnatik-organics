export function QualityBadgesStrip({ className = '' }: { className?: string }) {
  return (
    <div
      className={`rounded-2xl border border-[var(--border-subtle)] bg-[#fbf9f4] px-6 py-4 ${className}`.trim()}
    >
      <picture>
        <source srcSet="/images/brand/quality-badges.webp" type="image/webp" />
        <img
          src="/images/brand/quality-badges.png"
          alt="Karnatik Organics quality badges: 100% Organic, Sulfate Free, Paraben Free, Hand Made, ISO 9001:2015, and GMP Quality Product"
          width={652}
          height={120}
          loading="lazy"
          decoding="async"
          className="mx-auto h-auto max-h-28 w-full max-w-4xl object-contain mix-blend-multiply"
        />
      </picture>
    </div>
  );
}
