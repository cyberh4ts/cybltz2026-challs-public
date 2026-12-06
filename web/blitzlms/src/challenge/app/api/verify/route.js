import { cookies } from 'next/headers';
import { verifySession } from '../../../lib/session';
import { getFiles, setVerified } from '../../../lib/store';
import { redirect } from '../../../lib/html';
import { execFileSync } from 'child_process';
import fs from 'fs';
import path from 'path';

export const dynamic = 'force-dynamic';

const DATA_DIR = process.env.DATA_DIR || path.join(process.cwd(), 'data');

function inspectZip(zipPath) {
  let names;
  let longListing;
  try {
    names = execFileSync('unzip', ['-Z', '-1', zipPath], { encoding: 'utf8' })
      .split('\n')
      .filter(Boolean);
    longListing = execFileSync('unzip', ['-Z', zipPath], { encoding: 'utf8' });
  } catch {
    return { ok: false, message: 'cannot read archive' };
  }

  const entryLines = longListing
    .split('\n')
    .filter((l) => /^[-dlbcps][-rwxsStT]{9}\s/.test(l));

  for (let i = 0; i < names.length; i++) {
    const name = names[i];

    if (name.includes('/')) {
      return { ok: false, message: 'Invalid character in zip file' };
    }
    if (entryLines[i] && entryLines[i][0] === 'l') {
      return { ok: false, message: `Detected ${name} is a symlink` };
    }
  }
  return { ok: true };
}

export async function POST(req) {
  const uuid = await verifySession(cookies().get('session')?.value);
  if (!uuid) return new Response('No session.', { status: 401 });

  const form = await req.formData();
  const filename = path.basename(String(form.get('filename') || ''));
  if (!getFiles(uuid).some((f) => f.filename === filename)) {
    return redirect('/verify?error=' + encodeURIComponent('No such upload'));
  }

  const zipPath = path.join(DATA_DIR, 'unprocessed_files', uuid, filename);
  if (!fs.existsSync(zipPath)) {
    return redirect('/verify?error=' + encodeURIComponent('File missing'));
  }

  const result = inspectZip(zipPath);
  if (result.ok) {
    setVerified(uuid, filename);
    return redirect('/verify?ok=' + encodeURIComponent(`${filename} verified`));
  }
  return redirect('/verify?error=' + encodeURIComponent(result.message));
}
