# Aether applications

One responsive GUI is shared by browser/PWA, Capacitor Android/iOS and Tauri desktop.

## Connecting the apps
The desktop and mobile apps are clients: on first launch they open **Settings** and ask for your Aether server URL
(and API key if you set one), e.g. `https://aether.example.com`. The server allows the apps' origins through CORS
(`AETHER_CORS_ORIGINS`), and the Capacitor apps send requests through the native HTTP stack. Start a server with
`docker compose up` or `aether serve`. Use HTTPS for anything outside your own network.

### Plain-http servers on your LAN (e.g. `http://192.168.1.20:8000`)
Android and iOS block cleartext traffic by default. If you want that, add these steps to
`.github/workflows/apps.yml` (they were not committed automatically because the automation token cannot edit workflows):
```yaml
      # in the android job, right after `npx cap add android`
      - run: sed -i 's/<application /<application android:usesCleartextTraffic="true" /' android/app/src/main/AndroidManifest.xml
      # in the ios-simulator job, right after `npx cap add ios`
      - run: /usr/libexec/PlistBuddy -c "Add :NSAppTransportSecurity dict" -c "Add :NSAppTransportSecurity:NSAllowsLocalNetworking bool true" ios/App/App/Info.plist
```
With HTTPS none of this is needed. These two steps are untested in CI.

## Web / PWA
Run FastAPI and open its root URL. The manifest and service worker cache the shell; model execution still requires a reachable Aether API and inference provider. On iOS Safari use Share → Add to Home Screen.

## Android
Requires Node.js 20+, Java 17+ and Android SDK:
```bash
npm install
npx cap add android
npx cap sync android
cd android && ./gradlew assembleDebug
```
The debug APK is for local testing, not Play Store release signing. GitHub Actions builds and uploads this APK as an artifact.

## iOS
Requires macOS and Xcode:
```bash
npm install
npx cap add ios
npx cap sync ios
npx cap open ios
```
Normal iPhone installation and App Store distribution require Apple signing and provisioning. CI builds an unsigned iOS Simulator .app for simulator testing, not a device-installable IPA.

## Desktop
Requires Rust and Tauri platform prerequisites:
```bash
npm install
npx @tauri-apps/cli icon web/icon.svg
npm run desktop:build
```
GitHub Actions builds Windows, macOS and Linux packages. Linux requires WebKitGTK development libraries.

## Security
Provider credentials belong on the Aether server, never inside app binaries. The UI stores only the Aether API base URL and optional API key locally and sends it as `x-api-key`. Use TLS, authentication, rate limits and network controls.
