import { cookies } from 'next/headers';
import { randomUUID } from 'crypto';
import { signSession, verifySession } from '../../lib/session';
import { htmlResponse, esc } from '../../lib/html';
import { renderPage } from '../../lib/templates';

export const dynamic = 'force-dynamic';

export async function GET() {
  let uuid = await verifySession(cookies().get('session')?.value);
  let setCookie = null;
  if (!uuid) {
    uuid = randomUUID();
    const token = await signSession(uuid);
    setCookie = `session=${token}; Path=/; HttpOnly; SameSite=Lax`;
  }

  const html = renderPage('home', 'blitzLMS — Home', { uuid: esc(uuid) });
  const init = setCookie ? { headers: { 'set-cookie': setCookie } } : {};
  return htmlResponse(html, init);
}
