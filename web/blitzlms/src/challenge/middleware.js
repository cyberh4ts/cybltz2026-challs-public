import { NextResponse } from 'next/server';

export function middleware(req) {
  const auth = req.cookies.get('auth');
  if (!auth) {
    const url = req.nextUrl.clone();
    url.pathname = '/login';
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  matcher: ['/((?!login|api/login|_next/static|_next/image|favicon.ico).*)'],
};
