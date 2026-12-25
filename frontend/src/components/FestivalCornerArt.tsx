import type { FestivalCornerArtType } from '../types';

/** Original, lightweight inline SVG corner decorations (zero external assets or CDNs). */
export function FestivalCornerArt({
  art,
  primaryColor,
  accentColor,
  side = 'left',
}: {
  art: FestivalCornerArtType;
  primaryColor: string;
  accentColor: string;
  side?: 'left' | 'right';
}) {
  if (art === 'none') return null;

  const flip = side === 'right' ? 'scaleX(-1)' : undefined;
  const wrapClass =
    'pointer-events-none select-none opacity-85 drop-shadow-sm transition-opacity';

  const svgProps = {
    width: 56,
    height: 56,
    viewBox: '0 0 64 64',
    fill: 'none',
    'aria-hidden': true as const,
    style: flip ? { transform: flip } : undefined,
    className: wrapClass,
  };

  switch (art) {
    case 'holly':
      return (
        <svg {...svgProps}>
          <path d="M10 22 C18 8, 30 10, 32 22 C24 24, 16 26, 10 22Z" fill="#166534" />
          <path d="M32 22 C36 8, 50 10, 54 22 C44 26, 38 24, 32 22Z" fill="#15803D" />
          <circle cx="30" cy="24" r="4.5" fill="#DC2626" />
          <circle cx="36" cy="28" r="4" fill="#B91C1C" />
          <circle cx="28" cy="30" r="3.5" fill="#EF4444" />
          <path d="M18 36 L22 40 M22 36 L18 40" stroke="#E0F2FE" strokeWidth="1.5" strokeLinecap="round" />
        </svg>
      );
    case 'diya':
      return (
        <svg {...svgProps}>
          <path d="M32 10 C38 20, 40 26, 32 32 C24 26, 26 20, 32 10Z" fill="#FBBF24" />
          <path d="M32 17 C35 22, 36 26, 32 29 C28 26, 29 22, 32 17Z" fill="#FEF08A" />
          <path d="M12 34 Q32 52 52 34 Q42 38 32 38 Q22 38 12 34Z" fill={primaryColor} stroke={accentColor} strokeWidth="2" />
          <circle cx="18" cy="20" r="1.5" fill={accentColor} />
          <circle cx="48" cy="18" r="1.5" fill={accentColor} />
        </svg>
      );
    case 'kolam':
      return (
        <svg {...svgProps}>
          <circle cx="32" cy="32" r="20" stroke={accentColor} strokeWidth="2" strokeDasharray="4 4" />
          <path d="M32 10 L42 32 L32 54 L22 32 Z" stroke={primaryColor} strokeWidth="2" fill="none" />
          <path d="M10 32 L32 22 L54 32 L32 42 Z" stroke={primaryColor} strokeWidth="2" fill="none" />
          <circle cx="32" cy="32" r="4" fill={accentColor} />
          <circle cx="18" cy="18" r="2" fill={primaryColor} />
          <circle cx="46" cy="46" r="2" fill={primaryColor} />
        </svg>
      );
    case 'sugarcane':
      return (
        <svg {...svgProps}>
          <path d="M14 54 L36 10" stroke="#15803D" strokeWidth="6" strokeLinecap="round" />
          <path d="M21 40 L27 42 M26 30 L32 32 M31 20 L37 22" stroke="#FEF08A" strokeWidth="2" />
          <path d="M36 12 C46 8, 52 14, 56 22" stroke="#22C55E" strokeWidth="3" strokeLinecap="round" fill="none" />
          <path d="M35 16 C28 6, 20 8, 14 14" stroke="#16A34A" strokeWidth="3" strokeLinecap="round" fill="none" />
          <circle cx="48" cy="46" r="7" stroke={accentColor} strokeWidth="1.5" strokeDasharray="2 2" />
        </svg>
      );
    case 'tricolor_ribbon':
      return (
        <svg {...svgProps}>
          <path d="M6 12 Q24 22 46 8 L50 18 Q24 32 6 22Z" fill="#EA580C" />
          <path d="M6 22 Q24 32 50 18 L54 28 Q24 42 6 32Z" fill="#FFFFFF" stroke="#E2E8F0" strokeWidth="0.6" />
          <path d="M6 32 Q24 42 54 28 L58 38 Q24 52 6 42Z" fill="#16A34A" />
          <circle cx="28" cy="29" r="3.5" stroke="#1E3A8A" strokeWidth="1.2" fill="none" />
        </svg>
      );
    case 'marigold':
      return (
        <svg {...svgProps}>
          <circle cx="32" cy="30" r="16" fill="#F59E0B" />
          <circle cx="32" cy="30" r="11" fill="#EA580C" />
          <circle cx="32" cy="30" r="6" fill="#FDE047" />
          <path d="M22 46 Q32 56 42 46" stroke="#15803D" strokeWidth="3" strokeLinecap="round" fill="none" />
        </svg>
      );
    case 'crescent':
      return (
        <svg {...svgProps}>
          <path
            d="M38 14 A18 18 0 1 0 38 50 A14 14 0 1 1 38 14Z"
            fill={accentColor}
          />
          <polygon
            points="44,24 45.6,28.4 50,28.6 46.5,31.4 47.7,35.8 44,33.2 40.3,35.8 41.5,31.4 38,28.6 42.4,28.4"
            fill={accentColor}
          />
        </svg>
      );
    case 'lotus':
      return (
        <svg {...svgProps}>
          <path d="M32 14 C38 26, 38 36, 32 44 C26 36, 26 26, 32 14Z" fill={accentColor} />
          <path d="M18 24 C26 28, 30 36, 32 44 C22 42, 16 36, 18 24Z" fill={primaryColor} opacity="0.88" />
          <path d="M46 24 C38 28, 34 36, 32 44 C42 42, 48 36, 46 24Z" fill={primaryColor} opacity="0.88" />
          <path d="M16 46 Q32 54 48 46" stroke={accentColor} strokeWidth="2" strokeLinecap="round" />
        </svg>
      );
    case 'bell':
      return (
        <svg {...svgProps}>
          <path d="M32 12 C22 12, 18 24, 16 38 L48 38 C46 24, 42 12, 32 12Z" fill={accentColor} stroke={primaryColor} strokeWidth="1.5" />
          <circle cx="32" cy="43" r="4" fill={primaryColor} />
          <path d="M32 6 L32 12" stroke={primaryColor} strokeWidth="2.5" strokeLinecap="round" />
        </svg>
      );
    default:
      return null;
  }
}
