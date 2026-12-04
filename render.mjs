import fs from 'node:fs';
import vm from 'node:vm';
const data = fs.readFileSync('js/data.js', 'utf8');
const app = fs.readFileSync('js/app.js', 'utf8');
function slice(src, a, b) {
  const i = src.indexOf(a), j = src.indexOf(b, i);
  if (i < 0 || j < 0) throw new Error('slice miss: ' + a);
  return src.slice(i, j);
}
const engine = slice(app, 'const GROUND', 'const anim = {');
const animInit = 'const anim = { ex: null, side: null, t0: 0 };';
const pick = process.argv.slice(2).length ? process.argv.slice(2) : ['pushup-kb','hip-thrust','plank-pass'];
const phases = [0.0, 0.25, 0.50, 0.75];

const probe = `
globalThis.RESULT = {};
(function () {
  const out = globalThis.RESULT;
  const pick = ${JSON.stringify(pick)};
  const phases = ${JSON.stringify(phases)};
  const ghostsOf = (frames, cur, now, ex) => {
    const out2 = [];
    if (!cur.kb) return out2;
    [[100, 0.15], [200, 0.08]].forEach(([dt, o]) => {
      const g = frameAt(frames, now - dt, ex);
      if (g.kb && Math.abs(g.kb[0] - cur.kb[0]) + Math.abs(g.kb[1] - cur.kb[1]) > 4) out2.push([g.kb[0], g.kb[1], o]);
    });
    return out2;
  };
  for (const id of pick) {
    const ex = EXERCISES.find(e => e.id === id);
    if (!ex) continue;
    const n = ex.poses.length, seg = ex.seg, cyc = (n - 1) * 2 * seg;
    out[id] = {
      name: ex.name, n, cyc, unl: !!ex.unilateral,
      frames: phases.map(ph => {
        const now = ph * cyc;
        const sf = frameAt(ex.poses, now, ex);
        const ff = ex.posesFront ? frameAt(ex.posesFront, now, ex) : null;
        return {
          ph, now, u: frameU(ex.poses, now, ex),
          side: renderPose(sf, ex, false, false, now, frameU(ex.poses, now, ex), ghostsOf(ex.poses, sf, now, ex)),
          front: ff ? renderPose(ff, ex, true, false, now, null, ghostsOf(ex.posesFront, ff, now, ex)) : null
        };
      })
    };
  }
})();
`;
const ctx = vm.createContext({ Math, JSON, console });
vm.runInContext(data + engine + animInit + probe, ctx);
const RESULT = ctx.RESULT;

const outDir = 'unsloth-tmp/frames';
fs.mkdirSync(outDir, { recursive: true });

const wrap = (inner, w, h, title) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" font-family="Arial,sans-serif">`
  + `<rect width="${w}" height="${h}" fill="#0b1020"/>`
  + `<text x="14" y="24" fill="#fbbf24" font-size="15" font-weight="700">${title}</text>`
  + inner + '</svg>';

for (const [id, ex] of Object.entries(RESULT)) {
  const PW = 205, GAP = 8;
  const hasFront = !!ex.frames[0].front;
  const w = 24 + ex.frames.length * (PW + GAP);
  const topY = 44, sideH = Math.round(PW * 180 / 220);          // ~167
  const frontY = topY + sideH + 14 + 14;
  const h = hasFront ? frontY + sideH + 16 : topY + sideH + 16;
  let parts = '';
  ex.frames.forEach((fr, i) => {
    const x = 12 + i * (PW + GAP);
    parts += `<text x="${x + 2}" y="38" fill="#94a3b8" font-size="10">${fr.ph <= 0.01 ? 'bottom' : fr.ph === 0.5 ? 'top' : fr.ph === 0.25 ? 'up' : 'down'} t=${(fr.ph * ex.cyc).toFixed(0)}ms u=${fr.u.toFixed(2)}</text>`;
    parts += `<svg x="${x}" y="${topY}" width="${PW}" height="${sideH}" viewBox="0 0 220 180">${fr.side.replace(/^<svg[^>]*>/, '').replace(/<\/svg>\s*$/, '')}</svg>`;
    if (fr.front) {
      parts += `<text x="${x + 2}" y="${topY + sideH + 13}" fill="#64748b" font-size="9">front</text>`;
      parts += `<svg x="${x}" y="${frontY}" width="${PW}" height="${sideH}" viewBox="0 0 220 180">${fr.front.replace(/^<svg[^>]*>/, '').replace(/<\/svg>\s*$/, '')}</svg>`;
    }
  });
  parts += `<text x="12" y="${h - 3}" fill="#475569" font-size="9">side view (left) + front view (right) per phase; arrows are side-view only, comet phase = motion</text>`;
  const svg = wrap(parts, w, h, ex.name + (ex.unl ? ' (L/R)' : '') + '  ·  ' + ex.n + ' poses · cycle ' + ex.cyc + 'ms');
  fs.writeFileSync(outDir + '/' + id + '.svg', svg);
  console.log('wrote', id + '.svg');
}
