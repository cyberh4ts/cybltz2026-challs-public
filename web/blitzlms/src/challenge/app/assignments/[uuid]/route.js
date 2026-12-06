import { cookies } from 'next/headers';
import { verifySession } from '../../../lib/session';
import { htmlResponse, esc } from '../../../lib/html';
import { render, renderPage } from '../../../lib/templates';
import fs from 'fs';
import path from 'path';

export const dynamic = 'force-dynamic';

const DATA_DIR = process.env.DATA_DIR || path.join(process.cwd(), 'data');

export async function GET(req, { params }) {
  const sessionUuid = await verifySession(cookies().get('session')?.value);
  if (!sessionUuid) return new Response('No session.', { status: 401 });

  const uuid = params.uuid;
  if (uuid !== sessionUuid) {
    return new Response('Forbidden.', { status: 403 });
  }

  const dir = path.join(DATA_DIR, 'assignments', uuid);
  const file = new URL(req.url).searchParams.get('file');

  if (file) {
    const name = path.basename(file);
    const target = path.join(dir, name);
    try {
      const data = fs.readFileSync(target);
      return new Response(data, {
        headers: {
          'content-type': 'application/octet-stream',
          'content-disposition': `attachment; filename="${encodeURIComponent(name)}"`,
        },
      });
    } catch {
      return new Response('Not found.', { status: 404 });
    }
  }

  let entries = [];
  try {
    entries = fs.readdirSync(dir);
  } catch {
  }

  const items = entries.length
    ? entries
        .map((e) =>
          render('assignment_item', {
            uuid: esc(uuid),
            file: encodeURIComponent(e),
            name: esc(e),
          })
        )
        .join('')
    : render('assignment_empty');

  return htmlResponse(
    renderPage('assignments', 'blitzLMS — Assignments', { uuid: esc(uuid), items })
  );
}
