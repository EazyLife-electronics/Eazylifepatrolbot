#!/usr/bin/env python3
"""Patch the extracted Patrol Bot Android project for Android 12+ Bluetooth permissions.

The source Android project is kept in patrol-bot-app.zip. This script runs in CI
after extraction so the ZIP does not need to be manually rebuilt or uploaded.
"""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
manifest = root / "project/app/src/main/AndroidManifest.xml"
java = root / "project/app/src/main/java/ng/eazylife/patrolbot/MainActivity.java"

if not manifest.is_file() or not java.is_file():
    raise SystemExit("Expected AndroidManifest.xml or MainActivity.java was not found; refusing to build an unpatched APK.")

m = manifest.read_text(encoding="utf-8")
scan_permission = '    <uses-permission android:name="android.permission.BLUETOOTH_SCAN" android:usesPermissionFlags="neverForLocation" />'
if "android.permission.BLUETOOTH_SCAN" not in m:
    anchor = '    <uses-permission android:name="android.permission.BLUETOOTH_CONNECT" />'
    if anchor not in m:
        raise SystemExit("Could not find BLUETOOTH_CONNECT manifest declaration.")
    m = m.replace(anchor, anchor + "\n" + scan_permission, 1)
manifest.write_text(m, encoding="utf-8")

p = java.read_text(encoding="utf-8")
old_check = '''        if (Build.VERSION.SDK_INT >= 31
                && checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.BLUETOOTH_CONNECT}, REQ_BLUETOOTH);
            return;
        }'''
new_check = '''        // Android 12+ protects both paired-device access and cancelDiscovery().
        // HC-05 uses classic Bluetooth SPP; neverForLocation means scan results
        // are not used to derive the phone's physical location.
        if (Build.VERSION.SDK_INT >= 31
                && (checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED
                || checkSelfPermission(Manifest.permission.BLUETOOTH_SCAN) != PackageManager.PERMISSION_GRANTED)) {
            requestPermissions(new String[]{
                    Manifest.permission.BLUETOOTH_CONNECT,
                    Manifest.permission.BLUETOOTH_SCAN
            }, REQ_BLUETOOTH);
            return;
        }'''
if old_check in p:
    p = p.replace(old_check, new_check, 1)
elif "Manifest.permission.BLUETOOTH_SCAN" not in p:
    raise SystemExit("Could not locate the existing Bluetooth runtime permission check; refusing a partial patch.")

old_result = '''        if (requestCode == REQ_BLUETOOTH) {
            if (grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                beginConnect();
            } else {
                link("error", "Bluetooth permission was denied. Allow it in the app settings.");
            }
        }'''
new_result = '''        if (requestCode == REQ_BLUETOOTH) {
            boolean granted = Build.VERSION.SDK_INT < 31
                    || (checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED
                    && checkSelfPermission(Manifest.permission.BLUETOOTH_SCAN) == PackageManager.PERMISSION_GRANTED);
            if (granted) {
                beginConnect();
            } else {
                link("error", "Bluetooth permissions were denied. Allow Nearby devices for Patrol bot in Android app settings.");
            }
        }'''
if old_result in p:
    p = p.replace(old_result, new_result, 1)
elif "Nearby devices for Patrol bot" not in p:
    raise SystemExit("Could not locate the existing Bluetooth permission result handler; refusing a partial patch.")

java.write_text(p, encoding="utf-8")
print("Applied Android 12+ BLUETOOTH_SCAN and BLUETOOTH_CONNECT manifest/runtime permission fix.")
