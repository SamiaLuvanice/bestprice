const sharp = require(process.argv[2] + '/frontend/node_modules/sharp');
const { execFileSync } = require('child_process');
(async () => {
  const [,, w, d] = process.argv;
  const files = execFileSync('git', ['ls-files', 'frontend/tests/visual/__screenshots__'], { cwd: w, encoding: 'utf8' }).split('\n').filter(f => /\.png$/i.test(f));
  let same = 0, diff = [], changedBytes = 0;
  for (const f of files) {
    const a = await sharp(w + '/' + f).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
    const b = await sharp(d + '/' + f).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
    if (a.info.width === b.info.width && a.info.height === b.info.height && a.data.equals(b.data)) same++; else diff.push(f);
  }
  console.log(`referencias=${files.length} pixel_identicas=${same} diferentes=${diff.length}`); diff.forEach(f => console.log(f));
})();
