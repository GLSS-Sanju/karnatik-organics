import '@testing-library/jest-dom/vitest';
import { vi } from 'vitest';

// Stub canvas 2D context in jsdom so FestivalThemeLayer canvas animations don't spam test stderr
if (typeof HTMLCanvasElement !== 'undefined') {
  Object.defineProperty(HTMLCanvasElement.prototype, 'getContext', {
    configurable: true,
    value: vi.fn(() => null),
  });
}
