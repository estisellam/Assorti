export function formatShortDate(value: string): string {
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date(value));
}

export function getFirstName(displayName: string): string {
  const [firstName] = displayName.trim().split(/\s+/);
  return firstName || displayName;
}
