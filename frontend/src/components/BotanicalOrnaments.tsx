import React from 'react';

export type BotanicalVariant = 'coconut' | 'lavender' | 'marine' | 'rose' | 'lemon' | 'default';

export function BotanicalSprig({ className = '' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 56 26"
      fill="none"
      aria-hidden="true"
      className={`inline-block ${className}`}
    >
      <path
        d="M27 23C23 14 15 8 4 7C8 16 16 21 27 23Z"
        fill="#A8B99A"
        opacity="0.82"
      />
      <path
        d="M27 23C31 12 40 5 52 3C48 14 39 20 27 23Z"
        fill="#4D7442"
      />
      <path
        d="M27 23C29 16 36 10 47 6"
        stroke="#F8F5EB"
        strokeWidth="0.9"
        strokeLinecap="round"
        opacity="0.55"
      />
    </svg>
  );
}

export function BotanicalCornerBranch({
  className = '',
  flip = false,
}: {
  className?: string;
  flip?: boolean;
}) {
  return (
    <svg
      viewBox="0 0 180 140"
      fill="none"
      aria-hidden="true"
      className={`pointer-events-none select-none ${flip ? '-scale-x-100' : ''} ${className}`}
    >
      <path
        d="M170 8C130 34 86 68 24 128"
        stroke="#7D9672"
        strokeWidth="2"
        strokeLinecap="round"
        opacity="0.7"
      />
      {/* Upper olive leaves */}
      <path d="M138 30C132 14 114 8 98 14C108 26 122 32 138 30Z" fill="#A8B99A" opacity="0.72" />
      <path d="M142 32C156 24 168 34 170 48C156 46 146 40 142 32Z" fill="#6F8F61" opacity="0.7" />
      {/* Mid olive leaves */}
      <path d="M104 56C94 40 74 36 58 46C70 58 88 62 104 56Z" fill="#5D7E52" opacity="0.65" />
      <path d="M108 58C126 52 142 62 146 78C130 76 116 70 108 58Z" fill="#A8B99A" opacity="0.78" />
      {/* Lower leaves */}
      <path d="M70 86C58 70 38 68 24 80C38 92 54 94 70 86Z" fill="#A8B99A" opacity="0.7" />
      <path d="M74 88C92 84 108 94 114 112C96 108 82 102 74 88Z" fill="#4D7442" opacity="0.62" />
      <path d="M40 114C28 102 12 104 4 118C18 124 30 122 40 114Z" fill="#6F8F61" opacity="0.6" />
    </svg>
  );
}

const ACCENT_RENDERERS: Record<BotanicalVariant, () => React.ReactNode> = {
  coconut: () => (
    <>
      {/* Left palm frond */}
      <svg
        viewBox="0 0 90 90"
        fill="none"
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-1 -left-1 z-20 h-16 w-16 opacity-85 sm:h-20 sm:w-20"
      >
        <path d="M8 82C14 52 28 32 48 16" stroke="#3F6B3B" strokeWidth="2" strokeLinecap="round" />
        <path d="M18 58C8 46 6 32 14 22C24 34 26 48 18 58Z" fill="#58824E" opacity="0.82" />
        <path d="M28 44C20 30 22 14 34 8C42 22 40 36 28 44Z" fill="#7FA06D" opacity="0.85" />
        <path d="M22 68C34 58 50 58 60 66C46 76 32 76 22 68Z" fill="#4E7845" opacity="0.75" />
      </svg>
      {/* Right cracked coconut half & chamomile flower */}
      <svg
        viewBox="0 0 96 84"
        fill="none"
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-1 -right-1 z-20 h-16 w-20 sm:h-20 sm:w-[88px]"
      >
        <path d="M74 28C80 18 88 12 94 12C90 22 84 28 74 28Z" fill="#58824E" opacity="0.85" />
        <ellipse cx="64" cy="56" rx="22" ry="18" fill="#6D482E" />
        <ellipse cx="62" cy="55" rx="17" ry="13.5" fill="#FFFDF7" />
        <ellipse cx="61" cy="55" rx="11" ry="8.5" fill="#EDE4D3" />
        <circle cx="34" cy="64" r="7" fill="#FFFDF6" />
        <circle cx="34" cy="64" r="3" fill="#E3B34C" />
      </svg>
    </>
  ),
  lavender: () => (
    <>
      <svg
        viewBox="0 0 80 96"
        fill="none"
        aria-hidden="true"
        className="pointer-events-none absolute bottom-0 left-0 z-20 h-20 w-16 opacity-85"
      >
        <path d="M18 92C22 64 26 40 34 16" stroke="#5E7B52" strokeWidth="1.8" strokeLinecap="round" />
        {[22, 30, 38, 46, 54].map((y, idx) => (
          <g key={y}>
            <ellipse cx={33 - idx * 2} cy={y} rx="4" ry="2.6" fill="#7D5BA6" />
            <ellipse cx={27 - idx * 2} cy={y + 3} rx="3.8" ry="2.4" fill="#9A7BC2" />
          </g>
        ))}
      </svg>
      <svg
        viewBox="0 0 80 96"
        fill="none"
        aria-hidden="true"
        className="pointer-events-none absolute bottom-0 right-0 z-20 h-20 w-16 opacity-85"
      >
        <path d="M62 92C58 64 52 40 44 16" stroke="#5E7B52" strokeWidth="1.8" strokeLinecap="round" />
        {[20, 28, 36, 44, 52].map((y, idx) => (
          <g key={y}>
            <ellipse cx={45 + idx * 2} cy={y} rx="4" ry="2.6" fill="#7D5BA6" />
            <ellipse cx={51 + idx * 2} cy={y + 3} rx="3.8" ry="2.4" fill="#9A7BC2" />
          </g>
        ))}
      </svg>
    </>
  ),
  marine: () => (
    <>
      <svg
        viewBox="0 0 84 96"
        fill="none"
        aria-hidden="true"
        className="pointer-events-none absolute bottom-0 left-0 z-20 h-20 w-16 opacity-85"
      >
        <path d="M14 94C18 68 20 42 12 18" stroke="#2D6A4F" strokeWidth="2.2" strokeLinecap="round" />
        <path d="M18 70C8 58 6 44 14 34C24 46 24 60 18 70Z" fill="#52946D" opacity="0.82" />
        <path d="M22 52C32 42 40 42 44 52C34 60 26 60 22 52Z" fill="#78B18B" opacity="0.82" />
      </svg>
      <svg
        viewBox="0 0 84 96"
        fill="none"
        aria-hidden="true"
        className="pointer-events-none absolute bottom-0 right-0 z-20 h-20 w-16 opacity-85"
      >
        <path d="M68 94C64 68 62 40 70 16" stroke="#2D6A4F" strokeWidth="2.2" strokeLinecap="round" />
        <path d="M64 68C74 56 76 42 68 32C58 44 58 58 64 68Z" fill="#52946D" opacity="0.82" />
        <path d="M60 48C50 38 42 38 38 48C48 56 56 56 60 48Z" fill="#78B18B" opacity="0.82" />
      </svg>
    </>
  ),
  rose: () => (
    <>
      <svg
        viewBox="0 0 80 84"
        fill="none"
        aria-hidden="true"
        className="pointer-events-none absolute bottom-0 left-0 z-20 h-16 w-16 opacity-85"
      >
        <path d="M10 78C20 64 30 56 42 52" stroke="#4D7442" strokeWidth="1.8" strokeLinecap="round" />
        <path d="M18 66C10 56 12 44 22 40C28 50 26 60 18 66Z" fill="#6F9460" opacity="0.85" />
        <circle cx="34" cy="64" r="10" fill="#EA7B9B" opacity="0.85" />
        <circle cx="34" cy="64" r="6" fill="#D4577B" />
      </svg>
      <svg
        viewBox="0 0 88 88"
        fill="none"
        aria-hidden="true"
        className="pointer-events-none absolute bottom-0 right-0 z-20 h-[72px] w-[72px] opacity-90"
      >
        <path d="M58 40C68 30 78 28 86 34C78 44 68 46 58 40Z" fill="#5A834D" opacity="0.85" />
        <circle cx="58" cy="60" r="15" fill="#F293AE" />
        <circle cx="56" cy="59" r="10" fill="#DF688A" />
        <circle cx="55" cy="59" r="5" fill="#C44569" />
      </svg>
    </>
  ),
  lemon: () => (
    <>
      <svg
        viewBox="0 0 88 84"
        fill="none"
        aria-hidden="true"
        className="pointer-events-none absolute bottom-0 left-0 z-20 h-16 w-[72px] opacity-90"
      >
        <path d="M16 48C10 34 14 22 24 18C28 30 24 42 16 48Z" fill="#548244" />
        <circle cx="30" cy="60" r="16" fill="#F4C430" />
        <circle cx="30" cy="60" r="12.5" fill="#FFF8D6" />
        <circle cx="30" cy="60" r="10" fill="#FDE067" />
      </svg>
      <svg
        viewBox="0 0 88 84"
        fill="none"
        aria-hidden="true"
        className="pointer-events-none absolute bottom-0 right-0 z-20 h-16 w-[72px] opacity-90"
      >
        <path d="M68 46C76 34 74 22 64 18C58 30 60 40 68 46Z" fill="#548244" />
        <ellipse cx="56" cy="60" rx="18" ry="14" fill="#F4C430" />
        <circle cx="56" cy="59" r="9" fill="#FFF7D0" />
      </svg>
    </>
  ),
  default: () => null,
};

export function ProductBotanicalAccent({ variant }: { variant: BotanicalVariant }) {
  const render = ACCENT_RENDERERS[variant] || ACCENT_RENDERERS.default;
  return <>{render()}</>;
}
