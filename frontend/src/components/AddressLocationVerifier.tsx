import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  LocateFixed,
  MapPin,
  ShieldCheck,
} from 'lucide-react';
import { apiFetch } from '../api/client';
import { useToast } from '../context/ToastContext';
import type { LocationVerifyResult } from '../types';

export interface AddressToVerify {
  address_line1: string;
  address_line2?: string | null;
  landmark?: string | null;
  city: string;
  state: string;
  postal_code: string;
}

export interface LocationVerificationState {
  verified: boolean;
  confirmed: boolean;
  gpsLat: number | null;
  gpsLng: number | null;
  gpsVerified: boolean;
  result: LocationVerifyResult | null;
}

interface AddressLocationVerifierProps {
  address: AddressToVerify;
  onVerifiedChange: (state: LocationVerificationState) => void;
  onApplyMapAddress?: (patch: { city?: string; postal_code?: string; address_line1?: string }) => void;
  heading?: string;
  compact?: boolean;
}

function MatchBadge({ label, value }: { label: string; value: boolean | null | undefined }) {
  if (value === true) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200">
        <CheckCircle2 className="h-3 w-3" />
        {label}: Match
      </span>
    );
  }
  if (value === false) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2.5 py-0.5 text-[11px] font-semibold text-red-900 dark:bg-red-950/60 dark:text-red-200">
        <AlertTriangle className="h-3 w-3" />
        {label}: Mismatch
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-900 dark:bg-amber-950/60 dark:text-amber-200">
      <MapPin className="h-3 w-3" />
      {label}: Check
    </span>
  );
}

export function AddressLocationVerifier({
  address,
  onVerifiedChange,
  onApplyMapAddress,
  heading = 'Delivery Location, Map & GPS Verification',
  compact = false,
}: AddressLocationVerifierProps) {
  const { showToast } = useToast();
  const [verifying, setVerifying] = useState(false);
  const [result, setResult] = useState<LocationVerifyResult | null>(null);
  const [error, setError] = useState('');
  const [gpsLat, setGpsLat] = useState<number | null>(null);
  const [gpsLng, setGpsLng] = useState<number | null>(null);
  const [confirmed, setConfirmed] = useState(false);

  const fingerprint = useMemo(
    () =>
      [
        address.address_line1.trim().toLowerCase(),
        (address.address_line2 || '').trim().toLowerCase(),
        (address.landmark || '').trim().toLowerCase(),
        address.city.trim().toLowerCase(),
        address.state.trim().toLowerCase(),
        address.postal_code.trim(),
      ].join('|'),
    [
      address.address_line1,
      address.address_line2,
      address.landmark,
      address.city,
      address.state,
      address.postal_code,
    ]
  );

  // Reset verification & confirmation whenever the typed address or PIN changes
  useEffect(() => {
    setResult(null);
    setError('');
    setConfirmed(false);
    setGpsLat(null);
    setGpsLng(null);
    onVerifiedChange({
      verified: false,
      confirmed: false,
      gpsLat: null,
      gpsLng: null,
      gpsVerified: false,
      result: null,
    });
  }, [fingerprint]); // eslint-disable-line react-hooks/exhaustive-deps

  const emitState = (
    nextResult: LocationVerifyResult | null,
    nextConfirmed: boolean,
    nextLat: number | null,
    nextLng: number | null
  ) => {
    const canConfirm = Boolean(nextResult?.serviceable && (nextResult.can_confirm ?? true));
    onVerifiedChange({
      verified: Boolean(nextResult?.serviceable && canConfirm),
      confirmed: Boolean(nextResult?.serviceable && canConfirm && nextConfirmed),
      gpsLat: nextLat,
      gpsLng: nextLng,
      gpsVerified: Boolean(nextResult?.gps_verified),
      result: nextResult,
    });
  };

  const handleToggleConfirm = (checked: boolean) => {
    setConfirmed(checked);
    emitState(result, checked, gpsLat, gpsLng);
  };

  const runVerify = async (useGps: boolean) => {
    const activePin = address.postal_code.trim();
    if (!/^[1-9][0-9]{5}$/.test(activePin)) {
      setError('Enter or select a valid 6-digit Indian PIN code (e.g. 577201 or 577204) before verifying.');
      return;
    }

    setError('');
    setVerifying(true);
    setConfirmed(false);

    const submitVerification = async (lat: number | null, lng: number | null) => {
      try {
        const res = await apiFetch<LocationVerifyResult>('/api/v1/checkout/verify-location', {
          method: 'POST',
          body: JSON.stringify({
            postal_code: activePin,
            state: address.state.trim() || 'Karnataka',
            city: address.city.trim(),
            address_line1: address.address_line1.trim(),
            address_line2: (address.address_line2 || '').trim(),
            landmark: (address.landmark || '').trim(),
            gps_latitude: lat,
            gps_longitude: lng,
          }),
        });
        setResult(res);
        setGpsLat(lat);
        setGpsLng(lng);
        emitState(res, false, lat, lng);
        if (!res.serviceable || res.match_status === 'mismatch') {
          setError(res.message);
          showToast('Address and map location do not match yet. Please check below.', 'error');
        } else {
          showToast(res.message, 'success');
        }
      } catch (err) {
        setResult(null);
        emitState(null, false, null, null);
        setError(
          err instanceof Error ? err.message : 'Unable to verify delivery location right now.'
        );
      } finally {
        setVerifying(false);
      }
    };

    if (!useGps) {
      await submitVerification(null, null);
      return;
    }

    if (!navigator.geolocation) {
      setVerifying(false);
      setError(
        'Browser location access is unavailable on this device. Use "Check PIN & Map Preview" instead.'
      );
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        void submitVerification(
          Number(pos.coords.latitude.toFixed(6)),
          Number(pos.coords.longitude.toFixed(6))
        );
      },
      () => {
        setVerifying(false);
        setError(
          'Location permission was denied or timed out. Allow location permission in your browser to compare road & PIN on Google Maps, or use "Check PIN & Map Preview".'
        );
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
    );
  };

  const typedSummary = [
    address.address_line1.trim(),
    (address.address_line2 || '').trim(),
    (address.landmark || '').trim(),
    address.city.trim(),
    address.state.trim(),
    address.postal_code.trim(),
  ]
    .filter(Boolean)
    .join(', ');

  const canConfirm = Boolean(result?.serviceable && (result.can_confirm ?? true));
  const isMismatch = result?.match_status === 'mismatch';
  const isMatched = result?.match_status === 'matched';

  return (
    <div
      className={
        compact
          ? 'rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-4'
          : 'card-surface p-6'
      }
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className={compact ? 'text-sm font-bold' : 'text-xl font-bold'}>{heading}</h3>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Allow location permission so we can compare your typed road, city, and PIN code (e.g.
            577201 / 577204) with the Google Maps pin before confirming.
          </p>
        </div>
        {result?.serviceable && confirmed && canConfirm ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200">
            <ShieldCheck className="h-3.5 w-3.5" />
            Both Locations Confirmed
          </span>
        ) : isMismatch ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-3 py-1 text-xs font-semibold text-red-900 dark:bg-red-950/60 dark:text-red-200">
            <AlertTriangle className="h-3.5 w-3.5" />
            Location Mismatch
          </span>
        ) : result?.serviceable ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-3 py-1 text-xs font-semibold text-amber-900 dark:bg-amber-950/60 dark:text-amber-200">
            <MapPin className="h-3.5 w-3.5" />
            {result.gps_verified ? 'Confirm Match Below' : 'PIN Checked'}
          </span>
        ) : null}
      </div>

      <div className="mt-4 flex flex-wrap gap-2.5">
        <button
          type="button"
          onClick={() => void runVerify(true)}
          disabled={verifying}
          className="btn-primary px-4 py-2 text-xs"
        >
          <LocateFixed className="h-4 w-4" />
          {verifying ? 'Checking Location...' : 'Allow Location & Verify on Map'}
        </button>
        <button
          type="button"
          onClick={() => void runVerify(false)}
          disabled={verifying}
          className="btn-outline px-4 py-2 text-xs"
        >
          <MapPin className="h-4 w-4" />
          Check PIN &amp; Map Preview
        </button>
        {result?.google_maps_url && (
          <a
            href={result.google_maps_url}
            target="_blank"
            rel="noopener noreferrer"
            className="btn-outline inline-flex items-center gap-1.5 px-3 py-2 text-xs"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            Open in Google Maps
          </a>
        )}
      </div>

      {error && (
        <p
          role="alert"
          className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-200"
        >
          {error}
        </p>
      )}

      {result && (
        <div className="mt-4 space-y-4">
          {/* Status Summary + Match Badges */}
          <div
            className={`rounded-lg border px-3 py-2.5 text-xs ${
              isMismatch
                ? 'border-red-200 bg-red-50 text-red-900 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-200'
                : isMatched
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-900 dark:border-emerald-900/60 dark:bg-emerald-950/40 dark:text-emerald-200'
                  : 'border-amber-200 bg-amber-50 text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200'
            }`}
          >
            <p className="font-semibold">{result.message}</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              <MatchBadge label="PIN" value={result.pin_match} />
              <MatchBadge label="City" value={result.city_match} />
              <MatchBadge label="Road/Area" value={result.road_area_match} />
              {typeof result.similarity_score === 'number' && result.gps_verified && (
                <span className="inline-flex items-center rounded-full bg-white/70 px-2.5 py-0.5 text-[11px] font-semibold text-gray-800 dark:bg-black/30 dark:text-gray-200">
                  Similarity: {result.similarity_score}%
                </span>
              )}
            </div>
            {result.match_reasons && result.match_reasons.length > 0 && (
              <ul className="mt-2 list-disc space-y-0.5 pl-4 text-[11px]">
                {result.match_reasons.map((reason, idx) => (
                  <li key={idx}>{reason}</li>
                ))}
              </ul>
            )}
          </div>

          {/* Side-by-Side Comparison */}
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3 text-xs">
              <p className="font-bold uppercase tracking-wide text-[var(--text-muted)]">
                Typed Delivery Address
              </p>
              <p className="mt-1.5 text-[var(--text-primary)]">
                {typedSummary || 'No street address entered yet.'}
              </p>
              <p className="mt-1 font-semibold text-[var(--text-muted)]">
                PIN: {address.postal_code || '—'}
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3 text-xs">
              <p className="font-bold uppercase tracking-wide text-[var(--text-muted)]">
                {result.gps_verified ? 'GPS / Google Maps Address' : 'Map Search Preview'}
              </p>
              <p className="mt-1.5 text-[var(--text-primary)]">
                {result.map_address || result.region_label}
              </p>
              <p className="mt-1 font-semibold text-[var(--text-muted)]">
                PIN: {result.map_postal_code || 'Not detected'}
              </p>
              {onApplyMapAddress &&
                result.gps_verified &&
                (result.map_postal_code || result.map_city || result.map_road) &&
                isMismatch && (
                  <button
                    type="button"
                    onClick={() =>
                      onApplyMapAddress({
                        postal_code: result.map_postal_code || undefined,
                        city: result.map_city || undefined,
                        address_line1:
                          !address.address_line1.trim() && result.map_road
                            ? result.map_road
                            : undefined,
                      })
                    }
                    className="mt-2 inline-flex items-center gap-1 rounded-md border border-[var(--border-subtle)] px-2.5 py-1 text-[11px] font-semibold text-[var(--brand-primary)] hover:bg-[var(--bg-subtle)]"
                  >
                    Use Detected Map PIN / City
                  </button>
                )}
            </div>
          </div>

          {/* Embedded Google Map Preview */}
          {result.google_maps_embed_url && (
            <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)]">
              <iframe
                title="Delivery location map preview"
                src={result.google_maps_embed_url}
                className={compact ? 'h-48 w-full border-0' : 'h-64 w-full border-0'}
                loading="lazy"
                referrerPolicy="no-referrer-when-downgrade"
              />
            </div>
          )}

          {/* Explicit Confirmation Gate */}
          <label
            className={`flex items-start gap-2.5 rounded-xl border p-3 text-xs ${
              canConfirm
                ? 'cursor-pointer border-emerald-300 bg-emerald-50/70 text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-100'
                : 'cursor-not-allowed border-red-200 bg-red-50/60 text-red-900 opacity-80 dark:border-red-900/60 dark:bg-red-950/30 dark:text-red-200'
            }`}
          >
            <input
              type="checkbox"
              checked={confirmed}
              disabled={!canConfirm}
              onChange={(e) => handleToggleConfirm(e.target.checked)}
              className="mt-0.5 h-4 w-4 accent-[#183D27]"
            />
            <span>
              {canConfirm
                ? 'I confirm that both my typed delivery address (road, area, city, PIN) and the Google Maps location shown above are correct.'
                : 'Confirmation blocked: fix the mismatched PIN/city or re-verify GPS at the actual delivery point before confirming.'}
            </span>
          </label>
        </div>
      )}
    </div>
  );
}
