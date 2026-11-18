/** Production API URL rules. Development may use loopback HTTP. */

const LOOPBACK_HOST = /^(127\.0\.0\.1|localhost|10\.0\.2\.2|\[::1\])$/i;

export class ReleaseApiUrlError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ReleaseApiUrlError";
  }
}

export function parseApiUrl(raw: string): URL {
  const trimmed = raw.trim().replace(/\/$/, "");
  return new URL(trimmed.includes("://") ? trimmed : `https://${trimmed}`);
}

export function isLoopbackHost(hostname: string): boolean {
  return LOOPBACK_HOST.test(hostname);
}

export function validateApiBaseUrl(raw: string, isDev: boolean): string {
  const trimmed = raw.trim().replace(/\/$/, "");
  if (!trimmed) {
    throw new ReleaseApiUrlError(
      "Assorti is missing a production API URL. Set EXPO_PUBLIC_API_URL or expo.extra.apiUrl to a non-localhost HTTPS origin.",
    );
  }
  let parsed: URL;
  try {
    parsed = parseApiUrl(trimmed);
  } catch {
    throw new ReleaseApiUrlError("Assorti API URL is invalid. Provide a full URL including https://.");
  }
  if (isDev) {
    return trimmed;
  }
  if (isLoopbackHost(parsed.hostname)) {
    throw new ReleaseApiUrlError(
      "A production Assorti build cannot use localhost, 127.0.0.1, or 10.0.2.2 as the API URL. Set EXPO_PUBLIC_API_URL to the deployed HTTPS API.",
    );
  }
  if (parsed.protocol !== "https:") {
    throw new ReleaseApiUrlError(
      "A production Assorti build requires an HTTPS API URL. Development may still use HTTP on localhost.",
    );
  }
  return trimmed;
}
