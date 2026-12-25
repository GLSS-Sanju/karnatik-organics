import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Sparkles } from 'lucide-react';
import { apiFetch } from '../api/client';
import type { FestivalEffectType, PublicFestivalTheme } from '../types';
import { FestivalCornerArt } from './FestivalCornerArt';

const EFFECTS_PREF_KEY = 'ko_festival_effects';

function readEffectsPref(): boolean {
  try {
    const raw = window.localStorage.getItem(EFFECTS_PREF_KEY);
    return raw !== 'off';
  } catch {
    return true;
  }
}

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function isLowPowerDevice(): boolean {
  if (typeof window === 'undefined') return false;
  const nav = window.navigator as Navigator & { deviceMemory?: number };
  const lowCores = typeof nav.hardwareConcurrency === 'number' && nav.hardwareConcurrency <= 4;
  const lowMem = typeof nav.deviceMemory === 'number' && nav.deviceMemory <= 4;
  return lowCores || lowMem || window.innerWidth < 768;
}

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  size: number;
  rot: number;
  vRot: number;
  alpha: number;
  color: string;
  phase: number;
}

function paletteForEffect(effect: FestivalEffectType, primary: string, accent: string): string[] {
  switch (effect) {
    case 'snow':
      return ['#FFFFFF', '#F1F5F9', '#E0F2FE'];
    case 'diyas_sparkles':
      return ['#FDE047', '#FBBF24', '#FB923C', '#FEF9C3'];
    case 'colors_holi':
      return ['#EC4899', '#F59E0B', '#10B981', '#8B5CF6', '#06B6D4'];
    case 'tricolor':
      return ['#EA580C', '#FFFFFF', '#16A34A', '#1E3A8A'];
    case 'crescents_stars':
      return ['#FBBF24', '#FEF08A', '#34D399', '#FDE68A'];
    case 'lanterns':
      return ['#FDE047', '#FB923C', '#F59E0B', '#FEF3C7'];
    case 'kites':
      return [primary, accent, '#EF4444', '#0EA5E9', '#F59E0B'];
    case 'sugarcane_kolam':
      return ['#FEF08A', '#86EFAC', '#F59E0B', '#FFFFFF'];
    case 'petals':
    default:
      return [accent, primary, '#FDBA74', '#F9A8D4', '#FEF08A'];
  }
}

export function FestivalCanvasOverlay({
  festival,
  enabled,
}: {
  festival: PublicFestivalTheme;
  enabled: boolean;
}) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !enabled || festival.effect_type === 'none' || prefersReducedMotion()) {
      return;
    }
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let rafId = 0;
    let width = window.innerWidth;
    let height = window.innerHeight;
    let hidden = document.hidden;
    const pointer = { x: -9999, y: -9999, active: false };

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const resize = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();

    const baseCount =
      festival.effect_intensity === 'high' ? 46 : festival.effect_intensity === 'low' ? 18 : 30;
    const count = isLowPowerDevice() ? Math.max(10, Math.floor(baseCount * 0.5)) : baseCount;
    const colors = paletteForEffect(festival.effect_type, festival.primary_color, festival.accent_color);
    const risesUp = festival.effect_type === 'lanterns';

    const makeParticle = (randomY: boolean): Particle => ({
      x: Math.random() * width,
      y: randomY ? Math.random() * height : risesUp ? height + 20 : -20,
      vx: (Math.random() - 0.5) * (festival.effect_type === 'kites' ? 0.9 : 0.45),
      vy: risesUp
        ? -(0.35 + Math.random() * 0.65)
        : festival.effect_type === 'snow'
          ? 0.45 + Math.random() * 0.95
          : 0.4 + Math.random() * 0.85,
      size:
        festival.effect_type === 'lanterns' || festival.effect_type === 'kites'
          ? 7 + Math.random() * 6
          : festival.effect_type === 'colors_holi'
            ? 5 + Math.random() * 6
            : 2.5 + Math.random() * 4,
      rot: Math.random() * Math.PI * 2,
      vRot: (Math.random() - 0.5) * 0.03,
      alpha: 0.45 + Math.random() * 0.45,
      color: colors[Math.floor(Math.random() * colors.length)],
      phase: Math.random() * Math.PI * 2,
    });

    const particles: Particle[] = Array.from({ length: count }, () => makeParticle(true));

    const drawParticle = (p: Particle, time: number) => {
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.rot);
      const twinkle =
        festival.effect_type === 'diyas_sparkles' || festival.effect_type === 'crescents_stars'
          ? 0.55 + 0.45 * Math.sin(time * 0.004 + p.phase)
          : 1;
      ctx.globalAlpha = p.alpha * twinkle;
      ctx.fillStyle = p.color;

      switch (festival.effect_type) {
        case 'snow':
          ctx.beginPath();
          ctx.arc(0, 0, p.size, 0, Math.PI * 2);
          ctx.fill();
          break;
        case 'diyas_sparkles':
        case 'crescents_stars':
          // Four-point sparkle star
          ctx.beginPath();
          for (let i = 0; i < 4; i++) {
            const ang = (i * Math.PI) / 2;
            ctx.lineTo(Math.cos(ang) * p.size * 1.4, Math.sin(ang) * p.size * 1.4);
            ctx.lineTo(
              Math.cos(ang + Math.PI / 4) * p.size * 0.45,
              Math.sin(ang + Math.PI / 4) * p.size * 0.45,
            );
          }
          ctx.closePath();
          ctx.fill();
          break;
        case 'kites':
          ctx.beginPath();
          ctx.moveTo(0, -p.size);
          ctx.lineTo(p.size * 0.72, 0);
          ctx.lineTo(0, p.size);
          ctx.lineTo(-p.size * 0.72, 0);
          ctx.closePath();
          ctx.fill();
          break;
        case 'lanterns':
          ctx.beginPath();
          ctx.roundRect?.(-p.size * 0.5, -p.size * 0.65, p.size, p.size * 1.3, 3);
          if (!ctx.roundRect) {
            ctx.rect(-p.size * 0.5, -p.size * 0.65, p.size, p.size * 1.3);
          }
          ctx.fill();
          break;
        case 'tricolor':
          ctx.fillRect(-p.size, -p.size * 0.45, p.size * 2, p.size * 0.9);
          break;
        case 'sugarcane_kolam':
          ctx.beginPath();
          ctx.arc(0, 0, p.size * 0.75, 0, Math.PI * 2);
          ctx.fill();
          ctx.strokeStyle = festival.accent_color;
          ctx.lineWidth = 0.8;
          ctx.stroke();
          break;
        case 'petals':
          ctx.beginPath();
          ctx.ellipse(0, 0, p.size * 1.15, p.size * 0.55, 0, 0, Math.PI * 2);
          ctx.fill();
          break;
        case 'colors_holi':
        default:
          ctx.beginPath();
          ctx.arc(0, 0, p.size, 0, Math.PI * 2);
          ctx.fill();
          break;
      }
      ctx.restore();
    };

    const tick = (time: number) => {
      if (hidden) return;
      ctx.clearRect(0, 0, width, height);

      for (const p of particles) {
        // Soft cursor/touch swirl repulsion (never blocks pointer events)
        if (pointer.active) {
          const dx = p.x - pointer.x;
          const dy = p.y - pointer.y;
          const distSq = dx * dx + dy * dy;
          if (distSq > 1 && distSq < 120 * 120) {
            const dist = Math.sqrt(distSq);
            const force = (1 - dist / 120) * 0.65;
            p.x += (dx / dist) * force * 2.2;
            p.y += (dy / dist) * force * 1.2;
          }
        }

        p.x += p.vx + Math.sin(time * 0.001 + p.phase) * 0.25;
        p.y += p.vy;
        p.rot += p.vRot;

        if (risesUp && p.y < -30) {
          Object.assign(p, makeParticle(false));
        } else if (!risesUp && p.y > height + 30) {
          Object.assign(p, makeParticle(false));
        }
        if (p.x < -30) p.x = width + 20;
        if (p.x > width + 30) p.x = -20;

        drawParticle(p, time);
      }

      rafId = window.requestAnimationFrame(tick);
    };

    const onVisibility = () => {
      hidden = document.hidden;
      if (hidden) {
        window.cancelAnimationFrame(rafId);
      } else {
        rafId = window.requestAnimationFrame(tick);
      }
    };
    const onPointerMove = (e: PointerEvent) => {
      pointer.x = e.clientX;
      pointer.y = e.clientY;
      pointer.active = true;
    };
    const onPointerLeave = () => {
      pointer.active = false;
    };

    window.addEventListener('resize', resize, { passive: true });
    document.addEventListener('visibilitychange', onVisibility);
    window.addEventListener('pointermove', onPointerMove, { passive: true });
    window.addEventListener('pointerleave', onPointerLeave, { passive: true });
    if (!hidden) {
      rafId = window.requestAnimationFrame(tick);
    }

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener('resize', resize);
      document.removeEventListener('visibilitychange', onVisibility);
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerleave', onPointerLeave);
    };
  }, [festival, enabled]);

  if (!enabled || festival.effect_type === 'none' || prefersReducedMotion()) {
    return null;
  }

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      data-testid="festival-effects-canvas"
      className="pointer-events-none fixed inset-0 z-30 h-full w-full"
    />
  );
}

export function FestivalThemeLayer() {
  const [festival, setFestival] = useState<PublicFestivalTheme | null>(null);
  const [effectsEnabled, setEffectsEnabled] = useState<boolean>(() =>
    typeof window !== 'undefined' ? readEffectsPref() : true,
  );
  const [reducedMotion, setReducedMotion] = useState<boolean>(() => prefersReducedMotion());

  useEffect(() => {
    let alive = true;
    apiFetch<PublicFestivalTheme | null>('/api/v1/public/active-festival')
      .then((res) => {
        if (alive && res && res.id) setFestival(res);
      })
      .catch(() => {
        // Storefront stays completely normal when endpoint is unavailable
      });
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return;
    const mql = window.matchMedia('(prefers-reduced-motion: reduce)');
    const onChange = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    setReducedMotion(mql.matches);
    mql.addEventListener?.('change', onChange);
    return () => mql.removeEventListener?.('change', onChange);
  }, []);

  // Apply subtle CSS custom properties & snow pile flag strictly while a festival is active
  useEffect(() => {
    const root = document.documentElement;
    if (!festival) {
      root.removeAttribute('data-festival-slug');
      root.removeAttribute('data-festival-snow-pile');
      root.style.removeProperty('--festival-primary');
      root.style.removeProperty('--festival-accent');
      root.style.removeProperty('--festival-surface-tint');
      return;
    }
    root.setAttribute('data-festival-slug', festival.slug);
    root.style.setProperty('--festival-primary', festival.primary_color);
    root.style.setProperty('--festival-accent', festival.accent_color);
    root.style.setProperty('--festival-surface-tint', festival.surface_tint);
    if (festival.snow_pile_enabled && effectsEnabled && !reducedMotion) {
      root.setAttribute('data-festival-snow-pile', 'true');
    } else {
      root.removeAttribute('data-festival-snow-pile');
    }
    return () => {
      root.removeAttribute('data-festival-slug');
      root.removeAttribute('data-festival-snow-pile');
      root.style.removeProperty('--festival-primary');
      root.style.removeProperty('--festival-accent');
      root.style.removeProperty('--festival-surface-tint');
    };
  }, [festival, effectsEnabled, reducedMotion]);

  const toggleEffects = () => {
    setEffectsEnabled((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(EFFECTS_PREF_KEY, next ? 'on' : 'off');
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  if (!festival) return null;

  const isExternalLink =
    Boolean(festival.offer_link) &&
    (festival.offer_link!.startsWith('http://') || festival.offer_link!.startsWith('https://'));

  return (
    <>
      <FestivalCanvasOverlay festival={festival} enabled={effectsEnabled && !reducedMotion} />

      <div
        role="region"
        aria-label={`${festival.name} festival greeting`}
        style={{
          backgroundColor: festival.banner_bg_color,
          color: festival.banner_text_color,
        }}
        className="relative overflow-hidden px-4 py-2 text-xs shadow-xs"
      >
        {festival.banner_image_path && (
          <img
            src={festival.banner_image_path}
            alt=""
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-20"
          />
        )}

        <div className="relative z-10 mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2">
            {festival.corner_art !== 'none' && (
              <span className="hidden h-7 w-7 shrink-0 items-center justify-center sm:inline-flex">
                <FestivalCornerArt
                  art={festival.corner_art}
                  primaryColor={festival.primary_color}
                  accentColor={festival.accent_color}
                  side="left"
                />
              </span>
            )}
            <p className="font-medium leading-snug">
              <strong className="mr-1.5 font-semibold">{festival.name}:</strong>
              {festival.greeting_text}
            </p>
          </div>

          <div className="flex items-center gap-2">
            {festival.offer_link && festival.offer_label && (
              isExternalLink ? (
                <a
                  href={festival.offer_link}
                  rel="noopener noreferrer"
                  style={{
                    backgroundColor: festival.accent_color,
                    color: '#111914',
                  }}
                  className="rounded-full px-3 py-1 text-[11px] font-bold transition-opacity hover:opacity-90"
                >
                  {festival.offer_label}
                </a>
              ) : (
                <Link
                  to={festival.offer_link}
                  style={{
                    backgroundColor: festival.accent_color,
                    color: '#111914',
                  }}
                  className="rounded-full px-3 py-1 text-[11px] font-bold transition-opacity hover:opacity-90"
                >
                  {festival.offer_label}
                </Link>
              )
            )}

            {festival.effect_type !== 'none' && !reducedMotion && (
              <button
                type="button"
                onClick={toggleEffects}
                aria-pressed={effectsEnabled}
                aria-label={effectsEnabled ? 'Turn off festival effects' : 'Turn on festival effects'}
                className="inline-flex items-center gap-1 rounded-full border border-current/40 bg-black/20 px-2.5 py-1 text-[10px] font-semibold transition-colors hover:bg-black/35"
              >
                <Sparkles className="h-3 w-3" aria-hidden="true" />
                <span>{effectsEnabled ? 'Effects On' : 'Effects Off'}</span>
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Subtle corner artwork fixed softly in bottom corners only on large viewports (never blocks clicks) */}
      {festival.corner_art !== 'none' && effectsEnabled && !reducedMotion && (
        <>
          <div className="pointer-events-none fixed left-2 top-28 z-20 hidden opacity-70 lg:block">
            <FestivalCornerArt
              art={festival.corner_art}
              primaryColor={festival.primary_color}
              accentColor={festival.accent_color}
              side="left"
            />
          </div>
          <div className="pointer-events-none fixed right-2 top-28 z-20 hidden opacity-70 lg:block">
            <FestivalCornerArt
              art={festival.corner_art}
              primaryColor={festival.primary_color}
              accentColor={festival.accent_color}
              side="right"
            />
          </div>
        </>
      )}
    </>
  );
}
