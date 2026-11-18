export const seasonOptions = ["Spring", "Summer", "Fall", "Winter", "All season"];

export const occasionOptions = [
  "Everyday",
  "Work",
  "Evening",
  "Formal",
  "Travel",
  "Weekend",
];

export function normalizeOptional(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}
