import { getRequiredEnv } from "./env";
import { getCachedImageToken } from "./imageToken";

const UPLOADS_PATH_PREFIX = "/uploads/";

export function resolveMediaUrl(path: string | null): string | null {
  if (!path) {
    return null;
  }

  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }

  const apiUrl = new URL(getRequiredEnv("VITE_API_BASE_URL"));
  const origin = `${apiUrl.protocol}//${apiUrl.host}`;
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;

  // <img> tags cannot send an Authorization header, so stored-file URLs carry a
  // short-lived scoped token instead (see utils/imageToken.ts and AuthContext).
  if (normalizedPath.startsWith(UPLOADS_PATH_PREFIX)) {
    const token = getCachedImageToken();
    if (token) {
      return `${origin}${normalizedPath}?token=${encodeURIComponent(token)}`;
    }
  }

  return `${origin}${normalizedPath}`;
}
