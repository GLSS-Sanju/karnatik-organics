import type { FestivalCornerArtType } from '../types';

/** Authentic 24-spoke Ashoka Chakra SVG spokes helper */
const CHAKRA_SPOKES = Array.from({ length: 12 }, (_, i) => i * 15);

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

  const flip = side === 'right' && art !== 'tricolor_ribbon' ? 'scaleX(-1)' : undefined;
  const wrapClass =
    'pointer-events-none select-none opacity-90 drop-shadow-sm transition-opacity';

  const svgProps = {
    width: art === 'tricolor_ribbon' ? 84 : 60,
    height: art === 'tricolor_ribbon' ? 68 : 60,
    viewBox: art === 'tricolor_ribbon' ? '0 0 96 78' : '0 0 64 64',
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
          <circle cx="32" cy="24" r="16" fill="#FDE047" opacity="0.22" />
          <path d="M32 9 C39 19, 41 26, 32 33 C23 26, 25 19, 32 9Z" fill="#F59E0B" />
          <path d="M32 16 C35 21, 36 26, 32 30 C28 26, 29 21, 32 16Z" fill="#FEF08A" />
          <path d="M10 35 Q32 54 54 35 Q43 40 32 40 Q21 40 10 35Z" fill={primaryColor} stroke={accentColor} strokeWidth="2" />
          <path d="M14 35 Q32 44 50 35" stroke={accentColor} strokeWidth="1.4" opacity="0.85" />
          <circle cx="17" cy="20" r="1.6" fill="#FDE047" />
          <circle cx="48" cy="18" r="1.6" fill="#FDE047" />
        </svg>
      );
    case 'kolam':
      return (
        <svg {...svgProps}>
          <circle cx="32" cy="32" r="22" stroke={accentColor} strokeWidth="1.8" strokeDasharray="4 4" />
          <path d="M32 8 L43 32 L32 56 L21 32 Z" stroke={primaryColor} strokeWidth="2" fill="none" />
          <path d="M8 32 L32 21 L56 32 L32 43 Z" stroke={primaryColor} strokeWidth="2" fill="none" />
          <circle cx="32" cy="32" r="4.5" fill={accentColor} />
          <circle cx="16" cy="16" r="2.2" fill={primaryColor} />
          <circle cx="48" cy="16" r="2.2" fill={primaryColor} />
          <circle cx="16" cy="48" r="2.2" fill={primaryColor} />
          <circle cx="48" cy="48" r="2.2" fill={primaryColor} />
        </svg>
      );
    case 'sugarcane':
      return (
        <svg {...svgProps}>
          <path d="M14 55 L37 10" stroke="#15803D" strokeWidth="6" strokeLinecap="round" />
          <path d="M21 41 L27 43 M26 31 L32 33 M31 21 L37 23" stroke="#FEF08A" strokeWidth="2" />
          <path d="M37 12 C47 8, 53 14, 57 22" stroke="#16A34A" strokeWidth="3" strokeLinecap="round" fill="none" />
          <path d="M36 16 C29 6, 21 8, 15 14" stroke="#166534" strokeWidth="3" strokeLinecap="round" fill="none" />
          <circle cx="48" cy="46" r="7" stroke={accentColor} strokeWidth="1.5" strokeDasharray="2 2" />
        </svg>
      );
    case 'tricolor_ribbon':
      return (
        <svg
          {...svgProps}
          style={side === 'right' ? { transform: 'scaleX(-1)' } : undefined}
        >
          {/* Flagpole & finial */}
          <line x1="12" y1="6" x2="12" y2="74" stroke="#64748B" strokeWidth="3" strokeLinecap="round" />
          <circle cx="12" cy="6" r="3" fill="#D97706" />
          {/* Waving Indian National Flag */}
          <path
            d="M13 12 Q35 6 57 12 T86 12 L86 24 Q65 30 43 24 T13 24 Z"
            fill="#FF9933"
          />
          <path
            d="M13 24 Q35 18 57 24 T86 24 L86 36 Q65 42 43 36 T13 36 Z"
            fill="#FFFFFF"
            stroke="#E2E8F0"
            strokeWidth="0.6"
          />
          <path
            d="M13 36 Q35 30 57 36 T86 36 L86 48 Q65 54 43 48 T13 48 Z"
            fill="#138808"
          />
          {/* Ashoka Chakra (24 spokes) */}
          <g transform="translate(49.5, 30)">
            <circle r="5.2" stroke="#000080" strokeWidth="1.1" fill="none" />
            <circle r="1" fill="#000080" />
            {CHAKRA_SPOKES.map((deg) => (
              <line
                key={deg}
                x1={0}
                y1={-5.1}
                x2={0}
                y2={5.1}
                stroke="#000080"
                strokeWidth="0.55"
                transform={`rotate(${deg})`}
              />
            ))}
          </g>
          {/* Subtle tricolor bunting base accent */}
          <rect x="6" y="71" width="12" height="4" rx="1.5" fill="#78350F" />
        </svg>
      );
    case 'marigold':
      return (
        <svg {...svgProps}>
          <circle cx="32" cy="30" r="16" fill="#F59E0B" />
          <circle cx="32" cy="30" r="11" fill="#EA580C" />
          <circle cx="32" cy="30" r="6" fill="#FDE047" />
          <path d="M20 45 Q32 56 44 45" stroke="#15803D" strokeWidth="3" strokeLinecap="round" fill="none" />
        </svg>
      );
    case 'crescent':
      return (
        <svg {...svgProps}>
          <path
            d="M38 12 A19 19 0 1 0 38 52 A14.5 14.5 0 1 1 38 12Z"
            fill={accentColor}
          />
          <polygon
            points="44,23 45.6,27.4 50,27.6 46.5,30.4 47.7,34.8 44,32.2 40.3,34.8 41.5,30.4 38,27.6 42.4,27.4"
            fill="#FEF08A"
          />
          <circle cx="20" cy="18" r="1.4" fill="#FEF08A" opacity="0.85" />
          <circle cx="52" cy="40" r="1.3" fill="#FEF08A" opacity="0.75" />
        </svg>
      );
    case 'lotus':
      return (
        <svg {...svgProps}>
          <path d="M32 12 C39 25, 39 36, 32 45 C25 36, 25 25, 32 12Z" fill={accentColor} />
          <path d="M16 23 C25 27, 30 35, 32 45 C21 43, 14 36, 16 23Z" fill={primaryColor} opacity="0.9" />
          <path d="M48 23 C39 27, 34 35, 32 45 C43 43, 50 36, 48 23Z" fill={primaryColor} opacity="0.9" />
          <path d="M14 47 Q32 55 50 47" stroke="#15803D" strokeWidth="2.2" strokeLinecap="round" />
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

/** Tricolor pennant flag wall/garland draped subtly along the upper edges (pointer-events-none). */
export function TricolorFlagWall() {
  const pennants = [
    { x: 0, fill: '#FF9933' },
    { x: 32, fill: '#FFFFFF' },
    { x: 64, fill: '#138808' },
    { x: 96, fill: '#FF9933' },
    { x: 128, fill: '#FFFFFF' },
    { x: 160, fill: '#138808' },
    { x: 192, fill: '#FF9933' },
    { x: 224, fill: '#FFFFFF' },
    { x: 256, fill: '#138808' },
  ];

  const renderStrand = (side: 'left' | 'right') => (
    <svg
      key={side}
      width="290"
      height="54"
      viewBox="0 0 290 54"
      fill="none"
      aria-hidden="true"
      className={`pointer-events-none fixed top-0 z-20 hidden select-none opacity-85 lg:block ${
        side === 'left' ? 'left-0' : 'right-0'
      }`}
      style={side === 'right' ? { transform: 'scaleX(-1)' } : undefined}
    >
      <path d="M0 4 Q145 30 290 4" stroke="#64748B" strokeWidth="1.5" />
      {pennants.map((p, idx) => {
        const yBase = 4 + Math.sin(((idx + 0.5) / pennants.length) * Math.PI) * 14;
        return (
          <g key={p.x}>
            <polygon
              points={`${p.x + 2},${yBase} ${p.x + 28},${yBase + 1} ${p.x + 15},${yBase + 26}`}
              fill={p.fill}
              stroke={p.fill === '#FFFFFF' ? '#CBD5E1' : 'none'}
              strokeWidth="0.6"
            />
            {p.fill === '#FFFFFF' && (
              <circle
                cx={p.x + 15}
                cy={yBase + 10}
                r="2.6"
                stroke="#000080"
                strokeWidth="0.7"
                fill="none"
              />
            )}
          </g>
        );
      })}
    </svg>
  );

  return (
    <div data-testid="tricolor-flag-wall" aria-hidden="true" className="pointer-events-none">
      {renderStrand('left')}
      {renderStrand('right')}
    </div>
  );
}
