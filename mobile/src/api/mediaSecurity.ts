/** Credentials are only for the configured API's direct upload-file endpoint. */
export function mediaRequestHeaders(
  uri: string,
  apiBaseUrl: string,
  token: string | null,
): Record<string, string> | undefined {
  if (!token) return undefined;
  try {
    const api = new URL(apiBaseUrl);
    const media = new URL(uri);
    if (
      (api.protocol !== "https:" && api.protocol !== "http:") ||
      media.origin !== api.origin ||
      media.username || media.password ||
      !media.pathname.startsWith("/uploads/")
    ) {
      return undefined;
    }
    return { Authorization: `Bearer ${token}` };
  } catch {
    return undefined;
  }
}
