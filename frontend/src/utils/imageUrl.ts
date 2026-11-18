import { getRequiredEnv } from "./env";

export function resolveMediaUrl(path: string | null): string | null {
  if (!path) {
    return null;
  }

  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }

  const apiUrl = new URL(getRequiredEnv("VITE_API_BASE_URL"));
  const origin = `${apiUrl.protocol}//${apiUrl.host}`;
  return `${origin}${path.startsWith("/") ? path : `/${path}`}`;
}
