#!/usr/bin/env bash
# Local build: needs JDK 17, Android SDK (ANDROID_HOME) and Gradle 8.9+ on PATH. Output: android/app/build/outputs/apk/debug/
set -euo pipefail
cd "$(dirname "$0")/.."
python3 training_sandbox/test_sandbox.py && node tests/headless_core.js && node tests/smoke_ui.js
gradle -p android assembleDebug
ls -la android/app/build/outputs/apk/debug/
