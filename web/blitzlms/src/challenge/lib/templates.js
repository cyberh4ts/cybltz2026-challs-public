import fs from 'fs';
import path from 'path';
import { esc } from './html';

const DIR = path.join(process.cwd(), 'templates');
const cache = new Map();

function load(name) {
  const html = fs.readFileSync(path.join(DIR, `${name}.html`), 'utf8');
  return html;
}

export function render(name, vars = {}) {
  let html = load(name);
  for (const [k, v] of Object.entries(vars)) {
    const value = v == null ? '' : String(v);
    html = html.replaceAll(`{{${k}}}`, () => value);
  }
  return html.replace(/\{\{[a-zA-Z0-9_]+\}\}/g, '');
}

export function renderPage(name, title, vars = {}) {
  const body = render(name, vars);
  return render('layout', { title: esc(title), body });
}
