import type { ValidationIssue } from "./client";

/** Fixed translation keys only; never display server messages or submitted values. */
export function registrationValidationKey(issues: readonly ValidationIssue[]): string {
  const issue = issues[0];
  if (issue?.field === "email") return "auth.validation.email";
  if (issue?.field === "display_name") {
    return issue.type === "string_too_long"
      ? "auth.validation.displayNameMax"
      : "auth.validation.displayNameRequired";
  }
  if (issue?.field === "password") {
    if (issue.type === "missing" || issue.type === "string_too_short") {
      return "auth.validation.passwordMin";
    }
    if (issue.type === "value_error" || issue.type === "string_too_long") {
      return "auth.validation.passwordMax";
    }
  }
  return "errors.validation";
}
