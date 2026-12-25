import { formatHttpErrorMessage } from '../utils/httpStatus';

export class ApiError extends Error {
  status: number;
  details?: Array<{ field: string; message: string }>;

  constructor(
    message: string,
    status: number,
    details?: Array<{ field: string; message: string }>
  ) {
    super(message);
    this.status = status;
    this.details = details;
  }
}

const RAW_API_BASE = (import.meta.env?.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');

export function resolveApiUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) return path;
  if (!RAW_API_BASE) return path;
  return `${RAW_API_BASE}${path.startsWith('/') ? path : `/${path}`}`;
}

let cachedCsrfToken: string | null = null;

function readCookie(name: string): string | null {
  const parts = document.cookie ? document.cookie.split('; ') : [];
  for (const part of parts) {
    const idx = part.indexOf('=');
    if (idx === -1) continue;
    const key = decodeURIComponent(part.slice(0, idx));
    if (key === name) {
      return decodeURIComponent(part.slice(idx + 1));
    }
  }
  return null;
}

export async function ensureCsrfToken(): Promise<string> {
  const fromCookie = readCookie('ko_csrf_token');
  if (fromCookie) {
    cachedCsrfToken = fromCookie;
    return fromCookie;
  }
  if (cachedCsrfToken) {
    return cachedCsrfToken;
  }
  const resp = await fetch(resolveApiUrl('/api/v1/auth/csrf'), { credentials: 'include' });
  if (!resp.ok) {
    throw new ApiError(
      resp.status === 404
        ? 'Backend API is not connected on this host. Set VITE_API_BASE_URL to your live FastAPI backend URL.'
        : 'Unable to initialize security token.',
      resp.status,
    );
  }
  const ctype = resp.headers.get('content-type') || '';
  if (ctype.includes('text/html')) {
    throw new ApiError(
      'Backend API is not connected on this host (received HTML instead of JSON). Set VITE_API_BASE_URL to your live FastAPI backend URL.',
      503,
    );
  }
  const data = (await resp.json()) as { csrf_token: string };
  cachedCsrfToken = data.csrf_token;
  return data.csrf_token;
}

async function requestResponse(
  path: string,
  options: RequestInit = {}
): Promise<Response> {
  const method = (options.method || 'GET').toUpperCase();
  const headers = new Headers(options.headers || {});
  const isMutation = !['GET', 'HEAD', 'OPTIONS'].includes(method);

  if (isMutation) {
    const token = await ensureCsrfToken();
    headers.set('X-CSRF-Token', token);
  }

  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const doRequest = async () => {
    const controller = new AbortController();
    const externalSignal = options.signal;
    if (externalSignal) {
      if (externalSignal.aborted) controller.abort();
      else externalSignal.addEventListener('abort', () => controller.abort(), { once: true });
    }
    const isFormData = options.body instanceof FormData;
    const isVideoPath = path.includes('/home-videos') || path.includes('/videos');
    const timeoutMs = isFormData ? (isVideoPath ? 180000 : 60000) : 15000;
    const timerId = globalThis.setTimeout(() => controller.abort(), timeoutMs);
    try {
      return await fetch(resolveApiUrl(path), {
        ...options,
        method,
        headers,
        credentials: 'include',
        signal: controller.signal,
      });
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        throw new ApiError('Request timed out. Please check your connection and retry.', 408);
      }
      throw err;
    } finally {
      globalThis.clearTimeout(timerId);
    }
  };

  let resp = await doRequest();

  // Retry once if CSRF cookie rotated/expired
  if (resp.status === 403 && isMutation) {
    cachedCsrfToken = null;
    const freshToken = await ensureCsrfToken();
    headers.set('X-CSRF-Token', freshToken);
    resp = await doRequest();
  }

  if (!resp.ok) {
    let message = '';
    let details: Array<{ field: string; message: string }> | undefined;
    try {
      const payload = await resp.json();
      if (payload?.error?.message) {
        message = payload.error.message;
        details = payload.error.details;
        if (Array.isArray(details) && details.length > 0) {
          const formatted = details
            .map((d) => {
              const rawField = String(d?.field || '')
                .replace(/^body\./, '')
                .replace(/_/g, ' ')
                .trim();
              const cleanMsg = String(d?.message || 'Invalid input')
                .replace(/^Value error,\s*/i, '')
                .trim();
              if (!rawField || rawField === 'body') return cleanMsg;
              const label = rawField.charAt(0).toUpperCase() + rawField.slice(1);
              return `${label}: ${cleanMsg}`;
            })
            .filter(Boolean);
          if (formatted.length > 0) {
            message = formatted.join(' ');
          }
        }
      } else if (payload?.detail) {
        message = typeof payload.detail === 'string' ? payload.detail : '';
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(message || formatHttpErrorMessage(resp.status), resp.status, details);
  }

  return resp;
}

async function parseJsonSafe<T>(resp: Response): Promise<T> {
  const ctype = resp.headers.get('content-type') || '';
  if (resp.status !== 204 && ctype.includes('text/html')) {
    throw new ApiError(
      'Backend API is not connected on this host (received HTML instead of JSON). Configure VITE_API_BASE_URL or connect your live FastAPI backend.',
      503,
    );
  }
  return (await resp.json()) as T;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const resp = await requestResponse(path, options);
  if (resp.status === 204) {
    return undefined as T;
  }
  return parseJsonSafe<T>(resp);
}

export async function apiFetchWithHeaders<T>(
  path: string,
  options: RequestInit = {}
): Promise<{ data: T; headers: Headers }> {
  const resp = await requestResponse(path, options);
  if (resp.status === 204) {
    return { data: undefined as T, headers: resp.headers };
  }
  const data = await parseJsonSafe<T>(resp);
  return { data, headers: resp.headers };
}

export function formatInr(value: string | number): string {
  const num = typeof value === 'number' ? value : Number.parseFloat(value || '0');
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Number.isFinite(num) ? num : 0);
}
