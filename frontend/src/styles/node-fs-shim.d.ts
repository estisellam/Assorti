// Minimal ambient types for the handful of Node builtins cssTokenGuard.test.ts
// uses. Scoped module declarations only (no global augmentation), so this
// can't collide with the DOM lib's global setTimeout/setInterval signatures
// the way installing the full @types/node package would.
declare module "node:fs" {
  export function readdirSync(path: string): string[];
  export function readFileSync(path: string, encoding: string): string;
  export function statSync(path: string): { isDirectory(): boolean };
}

declare module "node:path" {
  export function join(...segments: string[]): string;
  export function relative(from: string, to: string): string;
}

declare const __dirname: string;
