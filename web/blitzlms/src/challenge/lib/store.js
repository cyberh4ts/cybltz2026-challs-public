import fs from 'fs';
import path from 'path';

const DATA_DIR = process.env.DATA_DIR || path.join(process.cwd(), 'data');
const STATE_FILE = path.join(DATA_DIR, 'state.json');

function readState() {
  try {
    return JSON.parse(fs.readFileSync(STATE_FILE, 'utf8'));
  } catch {
    return {};
  }
}

function writeState(state) {
  fs.mkdirSync(DATA_DIR, { recursive: true });
  fs.writeFileSync(STATE_FILE, JSON.stringify(state, null, 2));
}

export function recordUpload(uuid, filename) {
  const state = readState();
  if (!state[uuid]) state[uuid] = [];
  const existing = state[uuid].find((f) => f.filename === filename);
  if (!existing) {
    state[uuid].push({ filename, verified: false });
  }
  writeState(state);
}

export function setVerified(uuid, filename) {
  const state = readState();
  const entry = (state[uuid] || []).find((f) => f.filename === filename);
  if (entry) entry.verified = true;
  writeState(state);
}

export function getFiles(uuid) {
  return readState()[uuid] || [];
}

export function isVerified(uuid, filename) {
  return getFiles(uuid).some((f) => f.filename === filename && f.verified);
}
