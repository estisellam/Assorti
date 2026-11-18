import type { ValidationIssue } from "./client";

export type AuthField = "email" | "password" | "display_name";
export type AuthFieldErrors = Partial<Record<AuthField, string>>;
export type AuthFormValues = { email: string; password: string; display_name?: string };

function utf8Length(value: string): number {
  // React Native need not provide TextEncoder. Never trim a password.
  return Array.from(value).reduce((count, char) => {
    const point = char.codePointAt(0)!;
    return count + (point <= 0x7f ? 1 : point <= 0x7ff ? 2 : point <= 0xffff ? 3 : 4);
  }, 0);
}

/** Early usability checks; the server remains authoritative for email syntax. */
export function validateAuthForm(values: AuthFormValues, registering: boolean): AuthFieldErrors {
  const errors: AuthFieldErrors = {};
  const email = values.email.trim();
  if (!email) errors.email = "auth.validation.emailRequired";
  else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) errors.email = "auth.validation.email";
  if (!values.password) errors.password = "auth.validation.passwordRequired";
  else if (utf8Length(values.password) > 72) errors.password = "auth.validation.passwordMax";
  else if (registering && Array.from(values.password).length < 8) errors.password = "auth.validation.passwordMin";
  if (registering) {
    const name = (values.display_name ?? "").trim();
    if (!name) errors.display_name = "auth.validation.displayNameRequired";
    else if (Array.from(name).length > 255) errors.display_name = "auth.validation.displayNameMax";
  }
  return errors;
}

/** Only allowlisted field/category pairs reach copy; server text is never rendered. */
export function authValidationErrors(issues: readonly ValidationIssue[], registering: boolean): AuthFieldErrors {
  const errors: AuthFieldErrors = {};
  for (const issue of issues) {
    if (errors[issue.field]) continue;
    if (issue.field === "email") {
      errors.email = issue.type === "missing" || issue.type === "string_too_short"
        ? "auth.validation.emailRequired" : "auth.validation.email";
    } else if (issue.field === "password") {
      errors.password = issue.type === "missing" || issue.type === "string_type"
        ? "auth.validation.passwordRequired"
        : issue.type === "string_too_short"
          ? registering ? "auth.validation.passwordMin" : "auth.validation.passwordRequired"
          : "auth.validation.passwordMax";
    } else if (issue.field === "display_name" && registering) {
      errors.display_name = issue.type === "string_too_long"
        ? "auth.validation.displayNameMax" : "auth.validation.displayNameRequired";
    }
  }
  return errors;
}
