import { cookies } from 'next/headers';
import { verifySession } from '../../../lib/session';
import { isVerified } from '../../../lib/store';
import { redirect } from '../../../lib/html';
import { execFileSync } from 'child_process';
import fs from 'fs';
import path from 'path';

export const dynamic = 'force-dynamic';

const DATA_DIR = process.env.DATA_DIR || path.join(process.cwd(), 'data');

export async function POST(req) {
  const uuid = await verifySession(cookies().get('session')?.value);
  if (!uuid) return new Response('No session.', { status: 401 });

  const form = await req.formData();
  const filename = path.basename(String(form.get('filename') || ''));

  if (!isVerified(uuid, filename)) {
    return redirect('/verify?error=' + encodeURIComponent(`File ${filename} is not verified.`));
  }

  const zipPath = path.join(DATA_DIR, 'unprocessed_files', uuid, filename);
  if (!fs.existsSync(zipPath)) {
    return redirect('/verify?error=' + encodeURIComponent(`File missing.`));
  }

  const dest = path.join(DATA_DIR, 'assignments', uuid);
  fs.mkdirSync(dest, { recursive: true });

  try {
    execFileSync('unzip', ['-o', zipPath, '-d', dest], { stdio: 'ignore' });
  } catch {
  }

  return redirect(`/assignments/${uuid}`);
}
