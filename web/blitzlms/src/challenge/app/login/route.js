import { htmlResponse } from '../../lib/html';
import { renderPage } from '../../lib/templates';

export const dynamic = 'force-dynamic';

export async function GET() {
  return htmlResponse(renderPage('login', 'blitzLMS — Sign in'));
}
