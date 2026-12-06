// Small response helpers. All markup lives under challenge/templates/ and is
// rendered via lib/templates.js.
export function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  }[c]));
}

export function htmlResponse(html, init = {}) {
  return new Response(html, {
    ...init,
    headers: {
      'content-type': 'text/html; charset=utf-8',
      ...(init.headers || {}),
    },
  });
}

export function redirect(location, status = 303) {
  return new Response(null, { status, headers: { Location: location } });
}
