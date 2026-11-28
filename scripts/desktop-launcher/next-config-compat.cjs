// Launcher-only compatibility for Next's generated CJS config loader on Node 24.
// Preserve the existing TypeScript config and its API-origin validation verbatim.
const Module = require('node:module');
const path = require('node:path');
const originalResolve = Module._resolveFilename;
const configDir = path.resolve(__dirname, '../../apps/web');
Module._resolveFilename = function (request, parent, ...rest) {
  if (request === './src/lib/api-origin' && parent?.filename === path.join(configDir, 'next.config.compiled.js')) {
    return originalResolve.call(this, request + '.ts', parent, ...rest);
  }
  return originalResolve.call(this, request, parent, ...rest);
};
