export const dynamic = 'force-dynamic';

export async function POST() {
  return new Response('Invalid credentials', {
    status: 401,
    headers: { 'content-type': 'text/plain; charset=utf-8' },
  });
}
