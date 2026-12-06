import { SignJWT, jwtVerify } from 'jose';
import { randomBytes } from 'crypto';

const secret = new TextEncoder().encode(
  randomBytes(32)
);

export async function signSession(uuid) {
  return await new SignJWT({ uuid })
    .setProtectedHeader({ alg: 'HS256' })
    .setIssuedAt()
    .sign(secret);
}

export async function verifySession(token) {
  if (!token) return null;
  try {
    const { payload } = await jwtVerify(token, secret);
    return typeof payload.uuid === 'string' ? payload.uuid : null;
  } catch {
    return null;
  }
}
