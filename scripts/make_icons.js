// Draws the app icons (A4: gold one-line sprout with a ground line on deep green) from SVG with the bundled Chromium.
// Usage: node scripts/make_icons.js <out dir>
const {chromium} = require('playwright'); const fs = require('fs'); const path = require('path');
const out = process.argv[2]; fs.mkdirSync(out, {recursive: true});
const ART = '<path fill="none" stroke="url(#au)" stroke-linecap="round" stroke-linejoin="round" stroke-width="12" d="M254 384C254 340 250 300 260 256C280 190 324 156 374 148C370 206 324 248 260 256C226 250 190 234 150 206C192 194 238 216 256 290"/>' +
  '<path fill="none" stroke="url(#au)" stroke-linecap="round" stroke-width="10" stroke-opacity=".6" d="M186 392C230 380 280 380 326 392"/>';
const svg = (rx, scale) => '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><defs>' +
  '<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#15392F"/><stop offset="1" stop-color="#0A211A"/></linearGradient>' +
  '<linearGradient id="au" gradientUnits="userSpaceOnUse" x1="140" y1="140" x2="380" y2="410"><stop offset="0" stop-color="#F0DBA2"/><stop offset=".55" stop-color="#D4AF66"/><stop offset="1" stop-color="#A9813E"/></linearGradient></defs>' +
  '<rect width="512" height="512" rx="' + rx + '" fill="url(#g)"/><g transform="translate(256 270) scale(' + scale + ') translate(-256 -270)">' + ART + '</g></svg>';
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  const shot = async (file, size, rx, scale) => {
    await p.setViewportSize({width: size, height: size});
    await p.setContent('<html><body style="margin:0;background:transparent">' + svg(rx, scale).replace('<svg ', '<svg width="' + size + '" height="' + size + '" ') + '</body></html>');
    await p.screenshot({path: path.join(out, file), omitBackground: true});
  };
  await shot('icon-192.png', 192, 112, 1.25); await shot('icon-512.png', 512, 112, 1.25);
  await shot('icon-maskable-512.png', 512, 0, 1.0); await shot('apple-touch-icon.png', 180, 0, 1.25);
  await shot('favicon.png', 64, 112, 1.35);
  fs.writeFileSync(path.join(out, 'icon.svg'), svg(112, 1.25));
  await b.close();
})();
