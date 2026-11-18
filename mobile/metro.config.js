const path = require("path");
const { getDefaultConfig } = require("expo/metro-config");

// Must be set before getDefaultConfig() so Expo does not treat the parent
// Assorti repo as a Metro workspace (Watchman/crawler hang on that tree).
process.env.EXPO_NO_METRO_WORKSPACE_ROOT = "1";

const projectRoot = __dirname;

/** @type {import('expo/metro-config').MetroConfig} */
const config = getDefaultConfig(projectRoot);

config.projectRoot = projectRoot;
config.resolver.sourceExts = ["ts", "tsx", ...config.resolver.sourceExts.filter((ext) => ext !== "ts" && ext !== "tsx")];
config.watchFolders = [];
config.resolver.useWatchman = false;
config.resolver.nodeModulesPaths = [path.resolve(projectRoot, "node_modules")];
config.watcher = {
  ...config.watcher,
  healthCheck: { enabled: false },
};

module.exports = config;
