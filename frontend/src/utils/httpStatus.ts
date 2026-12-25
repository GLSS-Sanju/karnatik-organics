/**
 * Standardized human-readable HTTP status descriptions for UI error banners and toasts.
 */

export const HTTP_STATUS_LABELS: Record<number, { title: string; summary: string }> = {
  301: { title: 'HTTP 301 Moved Permanently', summary: 'This URL permanently moved to HTTPS or a canonical route.' },
  304: { title: 'HTTP 304 Not Modified', summary: 'Cached resource matches latest server version.' },
  308: { title: 'HTTP 308 Permanent Redirect', summary: 'Permanent redirect preserving request method.' },
  400: { title: 'HTTP 400 Bad Request', summary: 'Please inspect the submitted fields and retry.' },
  401: { title: 'HTTP 401 Unauthorized', summary: 'Please sign in to access this account action.' },
  403: { title: 'HTTP 403 Forbidden', summary: 'CSRF token expired or permission denied for your role.' },
  404: { title: 'HTTP 404 Not Found', summary: 'The requested product, order, or page could not be found.' },
  409: { title: 'HTTP 409 Conflict', summary: 'Stock reservation lock active, duplicate record, or state conflict.' },
  413: { title: 'HTTP 413 Payload Too Large', summary: 'File or request size exceeds the 5 MB limit.' },
  422: { title: 'HTTP 422 Validation Error', summary: 'One or more form inputs failed server validation.' },
  429: { title: 'HTTP 429 Too Many Requests', summary: 'Rate limit reached. Please pause briefly and try again.' },
  500: { title: 'HTTP 500 Internal Server Error', summary: 'Unexpected server issue. Please retry shortly.' },
  503: { title: 'HTTP 503 Service Unavailable', summary: 'Backend or database service is temporarily unavailable.' },
};

export function formatHttpErrorMessage(status: number, serverMessage?: string): string {
  const meta = HTTP_STATUS_LABELS[status];
  if (serverMessage && serverMessage.trim()) {
    return status >= 400 ? `[${status}] ${serverMessage.trim()}` : serverMessage.trim();
  }
  return meta ? `${meta.title}: ${meta.summary}` : `HTTP ${status} Error`;
}
