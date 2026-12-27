export type BotanicalVariant = 'coconut' | 'lavender' | 'marine' | 'rose' | 'lemon' | 'default';

export interface ProductPastelTheme {
  variant: BotanicalVariant;
  stageBg: string;
  cardBorder: string;
  pillBg: string;
  pillText: string;
  skinFocus: string;
}

const PRODUCT_THEMES: Array<{ key: string; theme: ProductPastelTheme }> = [
  {
    key: 'coconut',
    theme: {
      variant: 'coconut',
      stageBg: 'bg-[#F4EDE1] dark:bg-[#2A241B]',
      cardBorder: 'border-[#E5D9C3] dark:border-[#3D3528]',
      pillBg: 'bg-[#EFE3CE] dark:bg-[#3A3022]',
      pillText: 'text-[#6A4A28] dark:text-[#E5C99E]',
      skinFocus: 'Skin Brightening',
    },
  },
  {
    key: 'lavender',
    theme: {
      variant: 'lavender',
      stageBg: 'bg-[#EAE2F3] dark:bg-[#292234]',
      cardBorder: 'border-[#D9CCE9] dark:border-[#3E334E]',
      pillBg: 'bg-[#E3D7F1] dark:bg-[#382C4A]',
      pillText: 'text-[#4F3270] dark:text-[#D9C6F5]',
      skinFocus: 'For Dull Skin',
    },
  },
  {
    key: 'marine',
    theme: {
      variant: 'marine',
      stageBg: 'bg-[#F8E6E6] dark:bg-[#2E1919]',
      cardBorder: 'border-[#F0D0CF] dark:border-[#4D2625]',
      pillBg: 'bg-[#F5DCDC] dark:bg-[#422120]',
      pillText: 'text-[#7E1B19] dark:text-[#EBC4C3]',
      skinFocus: 'Oily & Combo',
    },
  },
  {
    key: 'rose',
    theme: {
      variant: 'rose',
      stageBg: 'bg-[#F9E3EA] dark:bg-[#342027]',
      cardBorder: 'border-[#EFCBD7] dark:border-[#4D2E39]',
      pillBg: 'bg-[#F5D6E0] dark:bg-[#462933]',
      pillText: 'text-[#7B2848] dark:text-[#F4BFD1]',
      skinFocus: 'For Dry Skin',
    },
  },
  {
    key: 'lemon',
    theme: {
      variant: 'lemon',
      stageBg: 'bg-[#FAF0D1] dark:bg-[#322B18]',
      cardBorder: 'border-[#ECE0B2] dark:border-[#494024]',
      pillBg: 'bg-[#F6E6B4] dark:bg-[#433A1D]',
      pillText: 'text-[#73510F] dark:text-[#F5DC93]',
      skinFocus: 'For Acne Skin',
    },
  },
];

const DEFAULT_THEME: ProductPastelTheme = {
  variant: 'default',
  stageBg: 'bg-[var(--bg-subtle)]',
  cardBorder: 'border-[var(--border-subtle)]',
  pillBg: 'bg-[var(--accent-pastel)]',
  pillText: 'text-[var(--brand-primary)]',
  skinFocus: '',
};

export function getProductPastelTheme(slugOrName: string): ProductPastelTheme {
  const normalized = slugOrName.toLowerCase();
  const match = PRODUCT_THEMES.find((entry) => normalized.includes(entry.key));
  return match ? match.theme : DEFAULT_THEME;
}

/**
 * Returns the static `.webp` counterpart path for bundled `/images/` PNG/JPG assets
 * so `<picture>` elements serve lightweight WebP with original format fallback.
 */
export function toWebpUrl(path: string): string | null {
  if (!path.startsWith('/images/')) {
    return null;
  }
  const webp = path.replace(/\.(jpe?g|png)$/i, '.webp');
  return webp === path ? null : webp;
}
