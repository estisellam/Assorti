#!/usr/bin/env node
const [major, minor] = process.versions.node.split(".").map(Number);
const supported = (major === 22 && minor >= 13) || (major === 24 && minor >= 3) || (major >= 26 && major % 2 === 0);
if (!supported) {
  console.error(`Expo SDK 58 requires Node 22.13+, 24.3+, or a supported even release 26+. Current: ${process.version}. Select the installed Node 26 runtime before starting Expo.`);
  process.exit(1);
}
