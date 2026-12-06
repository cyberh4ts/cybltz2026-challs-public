import { redirect } from '../lib/html';

export const dynamic = 'force-dynamic';

export async function GET() {
  return redirect('/home', 307);
}
