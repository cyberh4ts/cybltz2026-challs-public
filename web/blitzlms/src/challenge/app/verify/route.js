import { cookies } from 'next/headers';
import { verifySession } from '../../lib/session';
import { getFiles } from '../../lib/store';
import { htmlResponse, esc } from '../../lib/html';
import { render, renderPage } from '../../lib/templates';

export const dynamic = 'force-dynamic';

export async function GET(req) {
  const uuid = await verifySession(cookies().get('session')?.value);
  if (!uuid) {
    return htmlResponse(
      renderPage('message', 'blitzLMS — Verify', {
        message: 'Session unset',
      })
    );
  }

  const params = new URL(req.url).searchParams;
  const error = params.get('error');
  const ok = params.get('ok');
  let status = '';
  if (error) {
    status = render('status', { cls: 'text-danger', message: esc(error) });
  } else if (ok) {
    status = render('status', { cls: 'text-success', message: esc(ok) });
  }

  const files = getFiles(uuid);
  const rows = files.length
    ? files
        .map((f) =>
          render('verify_row', {
            filename: esc(f.filename),
            badge: f.verified
              ? '<span class="badge text-bg-success">verified</span>'
              : '<span class="badge text-bg-secondary">unverified</span>',
          })
        )
        .join('')
    : render('verify_empty');

  return htmlResponse(renderPage('verify', 'blitzLMS — Verify', { rows, status }));
}
