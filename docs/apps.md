# Aether applications

One responsive GUI is shared by browser/PWA, Capacitor Android/iOS and Tauri desktop.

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
