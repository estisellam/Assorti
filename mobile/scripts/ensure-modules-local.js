#!/usr/bin/env node
"use strict";

const { execFileSync, spawnSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const projectRoot = path.resolve(__dirname, "..");
const nodeModules = path.join(projectRoot, "node_modules");
const canary = path.join(nodeModules, "expo", "bin", "cli");

function isDataless(filePath) {
  try {
    const out = execFileSync("ls", ["-lO", filePath], { encoding: "utf8" });
    return /\bdataless\b/.test(out);
  } catch {
    return false;
  }
}

function markFileProviderIgnored(targetPath) {
  try {
    execFileSync("xattr", ["-w", "com.apple.fileprovider.ignore#P", "1", targetPath], {
      stdio: "ignore",
    });
  } catch {
    // Best-effort: File Provider may still evict files without this attribute.
  }
}

function hydrateDatalessFiles() {
  console.warn(
    [
      "",
      "⚠️  node_modules contains APFS/iCloud dataless files.",
      "    Expo hangs in an uninterruptible read while loading them (Ctrl+C will not work).",
      "    Hydrating local copies now — this is a one-time cost.",
      "",
    ].join("\n"),
  );

  markFileProviderIgnored(nodeModules);
  markFileProviderIgnored(path.join(projectRoot, ".expo"));

  const listed = spawnSync("find", [nodeModules, "-flags", "+dataless", "-type", "f", "-print0"], {
    encoding: "buffer",
    maxBuffer: 64 * 1024 * 1024,
  });

  if (listed.status !== 0 || !listed.stdout || listed.stdout.length === 0) {
    return;
  }

  const hydrate = spawnSync("xargs", ["-0", "cat"], {
    input: listed.stdout,
    stdio: ["pipe", "ignore", "inherit"],
  });

  if (hydrate.status !== 0) {
    console.warn(
      [
        "Some files could not be hydrated (iCloud dataless or stale file handles).",
        "Reinstall before starting Expo:",
        "  rm -rf node_modules && npm ci",
        "",
      ].join("\n"),
    );
  }
}

function main() {
  if (process.platform !== "darwin") {
    return;
  }
  if (!fs.existsSync(canary)) {
    return;
  }
  if (!isDataless(canary)) {
    markFileProviderIgnored(nodeModules);
    return;
  }
  hydrateDatalessFiles();
}

main();
