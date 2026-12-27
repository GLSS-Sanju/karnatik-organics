import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Gift, X } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useCustomerAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import type {
  PublicSpinWheelData,
  SpinDrawResult,
  SpinWheelMyStatus,
  SpinWheelSlicePublic,
} from '../types';

function describeArcPath(cx: number, cy: number, r: number, startDeg: number, endDeg: number): string {
  const rad = (deg: number) => ((deg - 90) * Math.PI) / 180;
  const x1 = cx + r * Math.cos(rad(startDeg));
  const y1 = cy + r * Math.sin(rad(startDeg));
  const x2 = cx + r * Math.cos(rad(endDeg));
  const y2 = cy + r * Math.sin(rad(endDeg));
  const large = endDeg - startDeg > 180 ? 1 : 0;
  return `M ${cx} ${cy} L ${x1} ${y1} A ${r} ${r} 0 ${large} 1 ${x2} ${y2} Z`;
}

export function SpinWheelSvg({
  slices,
  rotationDeg,
  size = 280,
}: {
  slices: Array<Pick<SpinWheelSlicePublic, 'label' | 'color_hex'>>;
  rotationDeg: number;
  size?: number;
}) {
  const count = slices.length;
  const sliceAngle = count > 0 ? 360 / count : 360;
  const cx = 140;
  const cy = 140;
  const r = 132;

  return (
    <div className="relative mx-auto flex items-center justify-center" style={{ width: size, height: size }}>
      {/* Top pointer marker */}
      <div
        aria-hidden="true"
        className="absolute -top-2 left-1/2 z-20 -translate-x-1/2 border-x-[10px] border-t-[18px] border-x-transparent border-t-[#C6A65B] drop-shadow"
      />
      <svg
        width={size}
        height={size}
        viewBox="0 0 280 280"
        style={{
          transform: `rotate(${rotationDeg}deg)`,
          transition: 'transform 3.6s cubic-bezier(0.17, 0.67, 0.14, 1)',
        }}
        className="rounded-full shadow-lg ring-4 ring-[#C6A65B]/70"
      >
        {slices.map((s, idx) => {
          const start = idx * sliceAngle;
          const end = start + sliceAngle;
          const midRad = ((start + sliceAngle / 2 - 90) * Math.PI) / 180;
          const tx = cx + r * 0.62 * Math.cos(midRad);
          const ty = cy + r * 0.62 * Math.sin(midRad);
          const textRot = start + sliceAngle / 2;
          return (
            <g key={`${s.label}-${idx}`}>
              <path d={describeArcPath(cx, cy, r, start, end)} fill={s.color_hex} stroke="#FFFDF6" strokeWidth="1.5" />
              <text
                x={tx}
                y={ty}
                fill="#FFFFFF"
                fontSize={count > 10 ? 9 : count > 7 ? 10.5 : 12}
                fontWeight="700"
                textAnchor="middle"
                dominantBaseline="middle"
                transform={`rotate(${textRot}, ${tx}, ${ty})`}
              >
                {s.label.slice(0, 14)}
              </text>
            </g>
          );
        })}
        <circle cx={cx} cy={cy} r="20" fill="#FFFDF6" stroke="#C6A65B" strokeWidth="3" />
      </svg>
    </div>
  );
}

export function SpinWheelWidget() {
  const { customer } = useCustomerAuth();
  const { showToast } = useToast();
  const [wheel, setWheel] = useState<PublicSpinWheelData | null>(null);
  const [status, setStatus] = useState<SpinWheelMyStatus | null>(null);
  const [open, setOpen] = useState(false);
  const [spinning, setSpinning] = useState(false);
  const [rotation, setRotation] = useState(0);
  const [lastResult, setLastResult] = useState<SpinDrawResult | null>(null);

  useEffect(() => {
    let alive = true;
    apiFetch<PublicSpinWheelData>('/api/v1/public/spin-wheel')
      .then((res) => {
        if (alive && res && res.enabled && res.slices.length >= 4) setWheel(res);
        else if (alive) setWheel(null);
      })
      .catch(() => null);
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (!open || !customer || !wheel) return;
    apiFetch<SpinWheelMyStatus>('/api/v1/spin-wheel/me')
      .then((res) => setStatus(res))
      .catch(() => null);
  }, [open, customer, wheel]);

  if (!wheel || !wheel.enabled) return null;

  const handleSpin = async () => {
    if (spinning || !customer) return;
    setSpinning(true);
    setLastResult(null);
    try {
      const result = await apiFetch<SpinDrawResult>('/api/v1/spin-wheel/spin', { method: 'POST' });
      const count = wheel.slices.length;
      const sliceAngle = 360 / count;
      const targetAngle = 360 - (result.winning_index * sliceAngle + sliceAngle / 2);
      const nextRot = rotation + 360 * 5 + ((targetAngle - (rotation % 360) + 360) % 360);
      setRotation(nextRot);

      const reduced =
        typeof window !== 'undefined' &&
        window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
      window.setTimeout(
        () => {
          setLastResult(result);
          setStatus((prev) =>
            prev
              ? {
                  ...prev,
                  spins_used: result.spins_used,
                  spins_remaining: result.spins_remaining,
                  prizes: [result.entry, ...prev.prizes],
                }
              : prev,
          );
          setSpinning(false);
          showToast(
            result.entry.prize_type === 'better_luck'
              ? 'Better luck next time!'
              : `You won: ${result.entry.prize_label}! Saved to your account.`,
            result.entry.prize_type === 'better_luck' ? 'info' : 'success',
          );
        },
        reduced ? 80 : 3700,
      );
    } catch (err) {
      setSpinning(false);
      showToast(err instanceof Error ? err.message : 'Unable to spin right now.', 'error');
    }
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Open Lucky Spin Wheel"
        style={{ bottom: 'calc(5rem + env(safe-area-inset-bottom, 0px))' }}
        className="ko-float-bottom no-print fixed left-5 z-40 inline-flex items-center gap-2 rounded-full bg-[#C6A65B] px-4 py-2.5 text-xs font-bold text-[#9C2220] shadow-lg ring-2 ring-[#FFFDF6] transition-transform hover:-translate-y-0.5"
      >
        <Gift className="h-4 w-4" aria-hidden="true" />
        <span>Spin &amp; Win</span>
      </button>

      {open && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={wheel.title}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
        >
          <div className="card-surface relative max-h-[92dvh] w-full max-w-md overflow-y-auto p-6 text-center">
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close spin wheel"
              className="absolute right-3 top-3 rounded-full border border-[var(--border-subtle)] p-1.5"
            >
              <X className="h-4 w-4" />
            </button>

            <h2 className="font-serif text-2xl font-bold text-[var(--text-primary)]">{wheel.title}</h2>
            {wheel.subtitle && <p className="mt-1 text-xs text-[var(--text-muted)]">{wheel.subtitle}</p>}

            <div className="my-5">
              <SpinWheelSvg slices={wheel.slices} rotationDeg={rotation} size={260} />
            </div>

            {lastResult && (
              <div className="mb-4 rounded-xl border border-[#C6A65B] bg-[var(--bg-subtle)] p-3 text-xs">
                <p className="font-bold text-[var(--text-primary)]">
                  {lastResult.entry.prize_type === 'better_luck'
                    ? 'Better luck next time!'
                    : `🎉 Congratulations — ${lastResult.entry.prize_label}`}
                </p>
                {lastResult.entry.reward_note && (
                  <p className="mt-0.5 text-[var(--text-muted)]">{lastResult.entry.reward_note}</p>
                )}
              </div>
            )}

            {!customer ? (
              <div className="space-y-2">
                <p className="text-xs text-[var(--text-muted)]">
                  Sign in to spin the wheel and save rewards to your account.
                </p>
                <Link to="/login" onClick={() => setOpen(false)} className="btn-primary inline-flex text-xs">
                  Sign In to Spin
                </Link>
              </div>
            ) : (
              <>
                <p className="mb-3 text-xs text-[var(--text-muted)]">
                  Spins left:{' '}
                  <strong>
                    {status ? status.spins_remaining : wheel.max_spins_per_customer} /{' '}
                    {wheel.max_spins_per_customer}
                  </strong>
                </p>
                <button
                  type="button"
                  disabled={spinning || Boolean(status && status.spins_remaining <= 0)}
                  onClick={() => void handleSpin()}
                  className="btn-primary w-full"
                >
                  {spinning
                    ? 'Spinning...'
                    : status && status.spins_remaining <= 0
                      ? 'No Spins Remaining'
                      : 'Spin Now'}
                </button>

                {status && status.prizes.length > 0 && (
                  <div className="mt-4 border-t border-[var(--border-subtle)] pt-3 text-left text-xs">
                    <p className="font-bold uppercase tracking-wide text-[var(--text-muted)]">Your Draws</p>
                    <ul className="mt-1.5 space-y-1">
                      {status.prizes.slice(0, 5).map((p) => (
                        <li key={p.id} className="flex items-center justify-between">
                          <span>{p.prize_label}</span>
                          <span className="text-[10px] text-[var(--text-muted)]">
                            {new Date(p.created_at).toLocaleDateString('en-IN')}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </>
  );
}
