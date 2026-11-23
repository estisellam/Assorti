import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";

// DESIGN_SPEC.md §11.1 ("luxury rules"): no gradients and no hard-coded
// rgba()/hex colours anywhere outside styles/tokens.css, which is the one file
// allowed to define the literal palette. Everything else must reference a
// token (var(--color-...)) or color-mix() over one.
const SRC_ROOT = join(__dirname, "..");
const EXEMPT_FILE = "tokens.css";
const VIOLATION_PATTERN = /gradient\(|rgba\(|#[0-9a-fA-F]{3,8}\b/;

function collectCssFiles(dir: string): string[] {
  const files: string[] = [];

  for (const entry of readdirSync(dir)) {
    const fullPath = join(dir, entry);
    const stats = statSync(fullPath);

    if (stats.isDirectory()) {
      files.push(...collectCssFiles(fullPath));
    } else if (entry.endsWith(".css") && entry !== EXEMPT_FILE) {
      files.push(fullPath);
    }
  }

  return files;
}

describe("CSS token guard", () => {
  it("has no gradients or hard-coded rgba()/hex colours outside styles/tokens.css", () => {
    const violations: string[] = [];

    for (const filePath of collectCssFiles(SRC_ROOT)) {
      const lines = readFileSync(filePath, "utf-8").split("\n");

      lines.forEach((line, index) => {
        if (VIOLATION_PATTERN.test(line)) {
          violations.push(`${relative(SRC_ROOT, filePath)}:${index + 1}: ${line.trim()}`);
        }
      });
    }

    expect(violations).toEqual([]);
  });
});
