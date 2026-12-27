import { useEffect, useRef, useState } from 'react';
import { apiFetch } from '../api/client';
import type { FestivalEffectType, PublicFestivalTheme } from '../types';
import { FestivalCornerArt, TricolorFlagWall } from './FestivalCornerArt';

/** Indian flag wall, waving flag corner art, and 3-jet flypast ONLY play on Independence Day or Republic Day. */
function isNationalFlagFestival(festival: PublicFestivalTheme): boolean {
  const slug = (festival.slug || '').toLowerCase();
  return slug === 'independence-day' || slug === 'republic-day';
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

interface FireworkSpark {
  x: number;
  y: number;
  vx: number;
  vy: number;
  life: number;
  maxLife: number;
  color: string;
}

interface JetSmoke {
  x: number;
  y: number;
  r: number;
  alpha: number;
  color: string;
}

function paletteForEffect(effect: FestivalEffectType, primary: string, accent: string): string[] {
  switch (effect) {
    case 'snow':
      return ['#FFFFFF', '#F1F5F9', '#E0F2FE', '#BAE6FD'];
    case 'diyas_sparkles':
      return ['#FDE047', '#FBBF24', '#FB923C', '#FEF9C3', '#F59E0B'];
    case 'colors_holi':
      return ['#EC4899', '#F59E0B', '#22C55E', '#8B5CF6', '#06B6D4', '#EF4444'];
    case 'tricolor':
      return ['#FF9933', '#FFFFFF', '#138808', '#000080'];
    case 'crescents_stars':
      return ['#FBBF24', '#FEF08A', '#FDE68A', '#E2E8F0'];
    case 'lanterns':
      return ['#FDE047', '#FB923C', '#F59E0B', '#FEF3C7'];
    case 'kites':
      return [primary, accent, '#EF4444', '#0EA5E9', '#F59E0B', '#10B981'];
    case 'sugarcane_kolam':
      return ['#FEF08A', '#F59E0B', '#FFFFFF', '#FDE68A'];
    case 'petals':
    default:
      return [accent, primary, '#FDBA74', '#F9A8D4', '#FEF08A'];
  }
}

function drawFighterJet(ctx: CanvasRenderingContext2D, x: number, y: number, scale: number) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  // Delta-wing jet silhouette facing right
  ctx.fillStyle = '#334155';
  ctx.beginPath();
  ctx.moveTo(18, 0);
  ctx.lineTo(4, -3.5);
  ctx.lineTo(-10, -13);
  ctx.lineTo(-13, -12);
  ctx.lineTo(-7, -3);
  ctx.lineTo(-15, -2.2);
  ctx.lineTo(-17, -6);
  ctx.lineTo(-19, -5.5);
  ctx.lineTo(-16.5, 0);
  ctx.lineTo(-19, 5.5);
  ctx.lineTo(-17, 6);
  ctx.lineTo(-15, 2.2);
  ctx.lineTo(-7, 3);
  ctx.lineTo(-13, 12);
  ctx.lineTo(-10, 13);
  ctx.lineTo(4, 3.5);
  ctx.closePath();
  ctx.fill();
  // Cockpit glint
  ctx.fillStyle = '#93C5FD';
  ctx.beginPath();
  ctx.ellipse(5, 0, 4.5, 1.4, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function drawSnowflake(ctx: CanvasRenderingContext2D, r: number) {
  ctx.lineWidth = Math.max(0.8, r * 0.16);
  ctx.lineCap = 'round';
  for (let i = 0; i < 6; i++) {
    ctx.rotate(Math.PI / 3);
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(0, -r);
    ctx.moveTo(0, -r * 0.58);
    ctx.lineTo(-r * 0.28, -r * 0.78);
    ctx.moveTo(0, -r * 0.58);
    ctx.lineTo(r * 0.28, -r * 0.78);
    ctx.stroke();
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

    const lowPower = isLowPowerDevice();
    const baseCount =
      festival.effect_intensity === 'high' ? 46 : festival.effect_intensity === 'low' ? 18 : 30;
    const count = lowPower ? Math.max(10, Math.floor(baseCount * 0.5)) : baseCount;
    const colors = paletteForEffect(festival.effect_type, festival.primary_color, festival.accent_color);
    const risesUp = festival.effect_type === 'lanterns';

    const makeParticle = (randomY: boolean): Particle => ({
      x: Math.random() * width,
      y: randomY ? Math.random() * height : risesUp ? height + 24 : -24,
      vx:
        festival.effect_type === 'kites'
          ? 0.45 + Math.random() * 0.55
          : (Math.random() - 0.5) * 0.45,
      vy: risesUp
        ? -(0.35 + Math.random() * 0.6)
        : festival.effect_type === 'kites'
          ? -0.25 + (Math.random() - 0.5) * 0.25
          : festival.effect_type === 'snow'
            ? 0.45 + Math.random() * 0.9
            : 0.4 + Math.random() * 0.8,
      size:
        festival.effect_type === 'lanterns' || festival.effect_type === 'kites'
          ? 9 + Math.random() * 7
          : festival.effect_type === 'colors_holi'
            ? 8 + Math.random() * 14
            : festival.effect_type === 'sugarcane_kolam'
              ? 6 + Math.random() * 5
              : festival.effect_type === 'snow'
                ? 4 + Math.random() * 5
                : 3.5 + Math.random() * 4.5,
      rot: Math.random() * Math.PI * 2,
      vRot: (Math.random() - 0.5) * (festival.effect_type === 'kites' ? 0.008 : 0.025),
      alpha: festival.effect_type === 'colors_holi' ? 0.22 + Math.random() * 0.24 : 0.5 + Math.random() * 0.4,
      color: colors[Math.floor(Math.random() * colors.length)],
      phase: Math.random() * Math.PI * 2,
    });

    const particles: Particle[] = Array.from({ length: count }, () => makeParticle(true));

    // Republic Day / Independence Day 3-jet flypast state
    let jetX = -140;
    let jetCooldown = 40;
    const smokeTrail: JetSmoke[] = [];
    const jetColors = ['#FF9933', '#FFFFFF', '#138808'];

    // Deepavali soft firework bursts
    const sparks: FireworkSpark[] = [];
    let lastBurst = 0;

    const spawnFirework = () => {
      const cx = width * (0.15 + Math.random() * 0.7);
      const cy = height * (0.14 + Math.random() * 0.28);
      const burstColors = ['#FDE047', '#F59E0B', '#FB923C', '#F472B6', '#FEF9C3'];
      const color = burstColors[Math.floor(Math.random() * burstColors.length)];
      const n = lowPower ? 12 : 20;
      for (let i = 0; i < n; i++) {
        const ang = (i / n) * Math.PI * 2 + Math.random() * 0.15;
        const speed = 1.2 + Math.random() * 1.9;
        sparks.push({
          x: cx,
          y: cy,
          vx: Math.cos(ang) * speed,
          vy: Math.sin(ang) * speed,
          life: 0,
          maxLife: 45 + Math.random() * 25,
          color,
        });
      }
    };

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
      ctx.strokeStyle = p.color;

      switch (festival.effect_type) {
        case 'snow':
          drawSnowflake(ctx, p.size);
          break;
        case 'diyas_sparkles':
          ctx.beginPath();
          for (let i = 0; i < 4; i++) {
            const ang = (i * Math.PI) / 2;
            ctx.lineTo(Math.cos(ang) * p.size * 1.45, Math.sin(ang) * p.size * 1.45);
            ctx.lineTo(
              Math.cos(ang + Math.PI / 4) * p.size * 0.42,
              Math.sin(ang + Math.PI / 4) * p.size * 0.42,
            );
          }
          ctx.closePath();
          ctx.fill();
          break;
        case 'crescents_stars':
          if (p.phase > Math.PI) {
            // Crescent moon
            ctx.beginPath();
            ctx.arc(0, 0, p.size * 1.2, 0.35, Math.PI * 1.65);
            ctx.arc(p.size * 0.45, 0, p.size * 0.92, Math.PI * 1.55, 0.45, true);
            ctx.closePath();
            ctx.fill();
          } else {
            // 5-point star
            ctx.beginPath();
            for (let i = 0; i < 5; i++) {
              const outer = (i * 2 * Math.PI) / 5 - Math.PI / 2;
              const inner = outer + Math.PI / 5;
              ctx.lineTo(Math.cos(outer) * p.size * 1.2, Math.sin(outer) * p.size * 1.2);
              ctx.lineTo(Math.cos(inner) * p.size * 0.5, Math.sin(inner) * p.size * 0.5);
            }
            ctx.closePath();
            ctx.fill();
          }
          break;
        case 'kites':
          // Diamond kite with crossed frame and fluttering tail
          ctx.beginPath();
          ctx.moveTo(0, -p.size);
          ctx.lineTo(p.size * 0.72, 0);
          ctx.lineTo(0, p.size);
          ctx.lineTo(-p.size * 0.72, 0);
          ctx.closePath();
          ctx.fill();
          ctx.strokeStyle = 'rgba(255,255,255,0.65)';
          ctx.lineWidth = 0.8;
          ctx.beginPath();
          ctx.moveTo(0, -p.size);
          ctx.lineTo(0, p.size);
          ctx.moveTo(-p.size * 0.72, 0);
          ctx.lineTo(p.size * 0.72, 0);
          ctx.stroke();
          // Wavy tail
          ctx.strokeStyle = p.color;
          ctx.lineWidth = 1.2;
          ctx.beginPath();
          ctx.moveTo(0, p.size);
          ctx.quadraticCurveTo(
            Math.sin(time * 0.006 + p.phase) * 5,
            p.size + 7,
            Math.cos(time * 0.005 + p.phase) * 4,
            p.size + 14,
          );
          ctx.stroke();
          break;
        case 'lanterns': {
          // Warm glowing sky lantern
          ctx.fillStyle = '#FB923C';
          ctx.beginPath();
          ctx.roundRect?.(-p.size * 0.45, -p.size * 0.65, p.size * 0.9, p.size * 1.2, 4);
          if (!ctx.roundRect) {
            ctx.rect(-p.size * 0.45, -p.size * 0.65, p.size * 0.9, p.size * 1.2);
          }
          ctx.fill();
          ctx.fillStyle = '#FEF08A';
          ctx.globalAlpha = p.alpha * (0.75 + 0.25 * Math.sin(time * 0.008 + p.phase));
          ctx.beginPath();
          ctx.ellipse(0, p.size * 0.2, p.size * 0.22, p.size * 0.34, 0, 0, Math.PI * 2);
          ctx.fill();
          break;
        }
        case 'tricolor':
          // Tumbling tricolor petal/ribbon
          ctx.beginPath();
          ctx.ellipse(0, 0, p.size * 1.25, p.size * 0.55, 0, 0, Math.PI * 2);
          ctx.fill();
          break;
        case 'sugarcane_kolam':
          ctx.lineWidth = 1.1;
          ctx.beginPath();
          ctx.moveTo(0, -p.size);
          ctx.lineTo(p.size, 0);
          ctx.lineTo(0, p.size);
          ctx.lineTo(-p.size, 0);
          ctx.closePath();
          ctx.stroke();
          ctx.beginPath();
          ctx.arc(0, 0, p.size * 0.28, 0, Math.PI * 2);
          ctx.fill();
          break;
        case 'colors_holi': {
          const grad = ctx.createRadialGradient(0, 0, p.size * 0.15, 0, 0, p.size);
          grad.addColorStop(0, p.color);
          grad.addColorStop(1, 'rgba(255,255,255,0)');
          ctx.fillStyle = grad;
          ctx.beginPath();
          ctx.arc(0, 0, p.size, 0, Math.PI * 2);
          ctx.fill();
          break;
        }
        case 'petals':
        default:
          ctx.beginPath();
          ctx.moveTo(0, -p.size);
          ctx.quadraticCurveTo(p.size * 0.9, -p.size * 0.2, 0, p.size);
          ctx.quadraticCurveTo(-p.size * 0.9, -p.size * 0.2, 0, -p.size);
          ctx.fill();
          break;
      }
      ctx.restore();
    };

    const tick = (time: number) => {
      if (hidden) return;
      ctx.clearRect(0, 0, width, height);

      // 1. Tricolor 3-jet flypast with fading saffron, white, and green smoke trails
      // Strictly restricted to Independence Day and Republic Day only.
      if (festival.effect_type === 'tricolor' && isNationalFlagFestival(festival)) {
        const formationY = Math.min(130, Math.max(78, height * 0.15));
        if (jetCooldown > 0) {
          jetCooldown -= 1;
        } else {
          jetX += lowPower ? 3.2 : 4.2;
          const offsets = [
            { dx: 0, dy: 0 },
            { dx: -34, dy: -22 },
            { dx: -34, dy: 22 },
          ];
          const trailOffsets = [
            { dy: -22, color: jetColors[0] }, // saffron upper
            { dy: 0, color: jetColors[1] },   // white lead
            { dy: 22, color: jetColors[2] },  // green lower
          ];
          for (const t of trailOffsets) {
            const sx = jetX - (t.dy === 0 ? 18 : 50);
            if (sx > -20 && sx < width + 40) {
              smokeTrail.push({
                x: sx,
                y: formationY + t.dy,
                r: 4 + Math.random() * 2.5,
                alpha: 0.62,
                color: t.color,
              });
            }
          }
          // Render fading smoke trail
          for (let i = smokeTrail.length - 1; i >= 0; i--) {
            const s = smokeTrail[i];
            s.alpha -= 0.0055;
            s.r += 0.08;
            if (s.alpha <= 0) {
              smokeTrail.splice(i, 1);
              continue;
            }
            ctx.save();
            ctx.globalAlpha = s.alpha;
            ctx.fillStyle = s.color;
            ctx.beginPath();
            ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
            ctx.fill();
            ctx.restore();
          }
          // Render 3 delta jets
          for (const o of offsets) {
            drawFighterJet(ctx, jetX + o.dx, formationY + o.dy, lowPower ? 0.8 : 1.0);
          }
          if (jetX > width + 220 && smokeTrail.length === 0) {
            jetX = -140;
            jetCooldown = 260;
          }
        }
      }

      // 2. Deepavali soft firework bursts
      if (festival.effect_type === 'diyas_sparkles') {
        if (time - lastBurst > (lowPower ? 3200 : 2100)) {
          lastBurst = time;
          spawnFirework();
        }
        for (let i = sparks.length - 1; i >= 0; i--) {
          const sp = sparks[i];
          sp.life += 1;
          sp.x += sp.vx;
          sp.y += sp.vy;
          sp.vy += 0.025;
          sp.vx *= 0.985;
          const a = Math.max(0, 1 - sp.life / sp.maxLife);
          if (a <= 0) {
            sparks.splice(i, 1);
            continue;
          }
          ctx.save();
          ctx.globalAlpha = a * 0.85;
          ctx.fillStyle = sp.color;
          ctx.beginPath();
          ctx.arc(sp.x, sp.y, 2.2, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        }
      }

      // 3. Ambient festival particles
      for (const p of particles) {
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
        if (p.x < -40) p.x = width + 30;
        if (p.x > width + 40) p.x = -30;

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

/**
 * Admin-controlled Festival Theme layer.
 * No top greeting banner and no visitor on/off toggle: when an admin turns a
 * festival switch ON in /admin/festivals, its artwork & effects run automatically.
 */
export function FestivalThemeLayer() {
  const [festival, setFestival] = useState<PublicFestivalTheme | null>(null);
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
    if (festival.snow_pile_enabled && !reducedMotion) {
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
  }, [festival, reducedMotion]);

  if (!festival) return null;

  const showNationalFlagArt = isNationalFlagFestival(festival);
  const showCornerArt =
    festival.corner_art !== 'none' &&
    (festival.corner_art !== 'tricolor_ribbon' || showNationalFlagArt);

  return (
    <>
      <FestivalCanvasOverlay festival={festival} enabled={!reducedMotion} />

      {showNationalFlagArt && <TricolorFlagWall />}

      {/* Subtle corner artwork fixed softly in upper corners only on large viewports (never blocks clicks) */}
      {showCornerArt && (
        <>
          <div className="pointer-events-none fixed left-2 top-24 z-20 hidden opacity-85 lg:block">
            <FestivalCornerArt
              art={festival.corner_art}
              primaryColor={festival.primary_color}
              accentColor={festival.accent_color}
              side="left"
            />
          </div>
          <div className="pointer-events-none fixed right-2 top-24 z-20 hidden opacity-85 lg:block">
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
