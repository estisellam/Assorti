const ACCESS_TOKEN_KEY = "assorte.accessToken";

interface JwtPayload {
  exp?: number;
}

export const tokenStorage = {
  get(): string | null {
    return window.localStorage.getItem(ACCESS_TOKEN_KEY);
  },
  set(token: string): void {
    window.localStorage.setItem(ACCESS_TOKEN_KEY, token);
  },
  clear(): void {
    window.localStorage.removeItem(ACCESS_TOKEN_KEY);
  },
};

export function isTokenExpired(token: string): boolean {
  const payload = decodeJwtPayload(token);
  if (!payload?.exp) {
    return false;
  }

  const nowInSeconds = Math.floor(Date.now() / 1000);
  return payload.exp <= nowInSeconds;
}

function decodeJwtPayload(token: string): JwtPayload | null {
  try {
    const [, payload] = token.split(".");
    if (!payload) {
      return null;
    }

    const base64 = payload.replace(/-/g, "+").replace(/_/g, "/");
    const padding = (4 - base64.length % 4) % 4;
    const normalized = base64.padEnd(base64.length + padding, "=");
    const decoded = window.atob(normalized);
    return JSON.parse(decoded) as JwtPayload;
  } catch {
    return null;
  }
}
