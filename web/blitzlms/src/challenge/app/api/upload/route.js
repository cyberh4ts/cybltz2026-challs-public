import { cookies } from 'next/headers';
import { verifySession } from '../../../lib/session';
import { recordUpload } from '../../../lib/store';
import { redirect } from '../../../lib/html';
import fs from 'fs';
import path from 'path';

export const dynamic = 'force-dynamic';

const DATA_DIR = process.env.DATA_DIR || path.join(process.cwd(), 'data');

export async function POST(req) {
  const uuid = await verifySession(cookies().get('session')?.value);
  if (!uuid) {
    return new Response('No session. Visit /home first.', { status: 401 });
  }

  const form = await req.formData();
  const file = form.get('file');
  if (!file || typeof file === 'string') {
    return new Response('Missing file.', { status: 400 });
  }

  const name = path.basename(file.name || '');
  if (!name || !name.toLowerCase().endsWith('.zip')) {
    return new Response('Only .zip archives are accepted.', { status: 400 });
  }

  const dir = path.join(DATA_DIR, 'unprocessed_files', uuid);
  fs.mkdirSync(dir, { recursive: true });
  const buf = Buffer.from(await file.arrayBuffer());
  fs.writeFileSync(path.join(dir, name), buf);

  recordUpload(uuid, name);

  return redirect('/verify');
}
