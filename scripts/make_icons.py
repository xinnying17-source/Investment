"""Draw the app icons (option A4: gold one-line sprout on deep green, the owner's choice).
Rendered from SVG by scripts/make_icons.js with the bundled Chromium; keeps the existing PNGs if that fails."""
import os, subprocess, sys
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
js = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'make_icons.js')
try:
    subprocess.run(['node', js, out], check=True, timeout=120)
except Exception as e:
    print('icons not redrawn (kept existing files):', e)
