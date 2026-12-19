# Aether applications

## Shared interface
The responsive dashboard in `web/` is the single UI shared by browser, PWA, Capacitor mobile and Tauri desktop shells. It supports model registry, orchestration planning/execution, benchmark profile registration, API connection settings, and a compact mobile navigation.

## Browser / PWA
Serve the FastAPI application and open its root URL. The manifest and service worker cache the application shell. The API remains a network service; offline mode does not run models.

## Android
Install Node.js 20+, Java 17+, and Android Studio. Run:
```bash
npm install
npx cap add android
npx cap sync android
npx cap open android
```
Build a debug APK with `cd android && ./gradlew assembleDebug`. The debug APK is unsigned for Play Store distribution but installable after the device allows debug app installs. For a signed release, configure Android signing secrets in the build environment.

## iOS
On macOS with Xcode:
```bash
npm install
npx cap add ios
npx cap sync ios
npx cap open ios
```
A normal iPhone install and App Store distribution require Apple signing/provisioning. A universally installable unsigned IPA is not a valid iOS distribution artifact. Use Xcode simulator builds for unsigned testing.

## Desktop
Install Rust and the platform prerequisites for Tauri 2, then:
```bash
npm install
npm run desktop:build
```
Tauri builds native Windows, macOS and Linux packages. The GitHub Actions workflow builds release artifacts for supported hosted runners.

## Security
Do not embed provider credentials in the application. The UI only stores the Aether API base URL and optional API key locally in browser storage and sends it to the server as `x-api-key`. Use TLS and a properly authenticated backend.
