import type { CapacitorConfig } from '@capacitor/cli';

// CapacitorHttp routes fetch() through the native stack, so the app can call an Aether server
// on your LAN or the internet without browser CORS / mixed-content limits.
const config: CapacitorConfig = {
  appId: 'io.aether.orchestrator',
  appName: 'Aether',
  webDir: 'web',
  plugins: { CapacitorHttp: { enabled: true } }
};
export default config;
