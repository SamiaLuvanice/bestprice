const sharp = require(process.argv[2] + '/frontend/node_modules/sharp');
const d = process.argv[3];
(async () => {
  const A = d + '/develop.png', B = d + '/head.png';
  for (const f of [A, B]) { const m = await sharp(f).metadata(); console.log(f.split('/').pop(), m.width + 'x' + m.height, 'channels=' + m.channels, 'palette=' + (m.paletteBitDepth ?? m.isPalette ?? '-')); }
  const a = await sharp(A).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const b = await sharp(B).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  if (a.info.width === b.info.width && a.info.height === b.info.height) {
    let se = 0, max = 0, n = a.data.length, big = 0;
    for (let i = 0; i < n; i++) { const e = a.data[i] - b.data[i]; se += e * e; const ae = Math.abs(e); if (ae > max) max = ae; if (ae > 16) big++; }
    const mse = se / n; console.log('PSNR(RGBA)=' + (10 * Math.log10(255 * 255 / mse)).toFixed(2) + ' dB maxdiff=' + max + ' canais_com_diff>16=' + (100 * big / n).toFixed(3) + '%');
  } else console.log('dimensões diferentes');
  const W = a.info.width, H = a.info.height;
  // side by side at display sizes on white background (as rendered)
  for (const size of [96, 144, 288]) {
    const ra = await sharp(A).resize({ width: size }).flatten({ background: '#ffffff' }).png().toBuffer();
    const rb = await sharp(B).resize({ width: size }).flatten({ background: '#ffffff' }).png().toBuffer();
    const h = Math.round(size * H / W);
    await sharp({ create: { width: size * 2 + 10, height: h, channels: 3, background: '#ffffff' } }).composite([{ input: ra, left: 0, top: 0 }, { input: rb, left: size + 10, top: 0 }]).png().toFile(`${d}/lado-a-lado-${size}px.png`);
  }
  // 1:1 crops of edges/gradients, upscaled 3x nearest
  const crops = { 'cabeca-borda': { left: Math.round(W*0.30), top: Math.round(H*0.05), width: 220, height: 160 }, 'centro-degrade': { left: Math.round(W*0.40), top: Math.round(H*0.40), width: 220, height: 160 } };
  for (const [name, r] of Object.entries(crops)) {
    const ca = await sharp(A).extract(r).flatten({ background: '#ffffff' }).resize({ width: r.width * 2, kernel: 'nearest' }).png().toBuffer();
    const cb = await sharp(B).extract(r).flatten({ background: '#ffffff' }).resize({ width: r.width * 2, kernel: 'nearest' }).png().toBuffer();
    await sharp({ create: { width: r.width * 4 + 10, height: r.height * 2, channels: 3, background: '#ff00ff' } }).composite([{ input: ca, left: 0, top: 0 }, { input: cb, left: r.width * 2 + 10, top: 0 }]).png().toFile(`${d}/zoom-${name}.png`);
  }
})();
