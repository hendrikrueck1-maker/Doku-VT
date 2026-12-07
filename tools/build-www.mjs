// Doku VT – Web-Dateien für die Android-App zusammenstellen.
// Kopiert genau die Dateien, die die App braucht, nach www/ (wird von Capacitor ins APK gepackt).
// Bewusst NICHT dabei: sw.js (in der App gibt es keinen Service Worker), Tests, Doku, kameratest.html.
import { cpSync, mkdirSync, rmSync, existsSync } from 'node:fs';

const FILES = ['index.html', 'manifest.json', 'version.json',
  'icon-192.png', 'icon-512.png', 'icon-maskable-512.png', 'apple-touch-icon.png'];

rmSync('www', { recursive: true, force: true });
mkdirSync('www');
for (const f of FILES) {
  if (!existsSync(f)) { console.error(`Fehlt: ${f}`); process.exit(1); }
  cpSync(f, `www/${f}`);
}
console.log(`www/ bereit (${FILES.length} Dateien)`);
