import * as authService from "../services/authService";

interface CachedImageToken {
  token: string;
  expiresAt: number;
}

const REFRESH_MARGIN_MS = 30_000;

let cached: CachedImageToken | null = null;
let refreshTimer: ReturnType<typeof setTimeout> | null = null;

export function getCachedImageToken(): string | null {
  if (!cached || cached.expiresAt <= Date.now()) {
    return null;
  }
  return cached.token;
}

export async function refreshImageToken(): Promise<void> {
  try {
    const response = await authService.getImageToken();
    cached = {
      token: response.token,
      expiresAt: Date.now() + response.expires_in * 1000,
    };
    scheduleRefresh(response.expires_in);
  } catch {
    // Stored images simply won't load until the next successful refresh;
    // never let this break login/session restore.
  }
}

export function clearImageToken(): void {
  cached = null;
  if (refreshTimer) {
    clearTimeout(refreshTimer);
    refreshTimer = null;
  }
}

function scheduleRefresh(expiresInSeconds: number): void {
  if (refreshTimer) {
    clearTimeout(refreshTimer);
  }
  const delayMs = Math.max(expiresInSeconds * 1000 - REFRESH_MARGIN_MS, REFRESH_MARGIN_MS);
  refreshTimer = setTimeout(() => {
    void refreshImageToken();
  }, delayMs);
}
