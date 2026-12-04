import fs from 'node:fs'; import vm from 'node:vm';
const app = fs.readFileSync('js/app.js','utf8'), data = fs.readFileSync('js/data.js','utf8');
const engine = app.slice(app.indexOf('function asLimbs'), app.indexOf('const anim = {')) + 'const anim = { ex:null, side:null, t0:0 };\n';
const ctx = vm.createContext({ Math, JSON, console });
vm.runInContext(data + engine + `globalThis.R = (function(){
  const LIMB = { armsF:'arm F', armsB:'arm B', legsF:'leg F', legsB:'leg B' };
  const res = [];
  for (const ex of EXERCISES) {
    const rows = [];
    for (const side of ['side','front']) {
      const fr = ex.poses.map(p => p[side] || p.side || p);
      const seg = ex.seg || 850, cyc = (fr.length-1)*2*seg, Dt = 1000/30;
      const bl = {}, gaps = [];
      for (let t=0; t<cyc; t+=Dt) {
        const f = frameAt(fr, t, ex);
        for (const k in LIMB) {
          const L = asLimbs(f[k]); if (!L.length) continue;
          for (let i=2;i<L[0].length;i+=2) {
            const key = LIMB[k]+' '+(i===2?'upper':'lower');
            const d = Math.hypot(L[0][i]-L[0][i-2], L[0][i+1]-L[0][i-1]);
            (bl[key] = bl[key]||[]).push(d);
          }
        }
        if (f.kb) { let m = 1e9;
          for (const k of ['armsF','armsB']) { const L = asLimbs(f[k]); if(!L.length) continue;
            const e = L[0]; m = Math.min(m, Math.hypot(e[e.length-2]-f.kb[0], e[e.length-1]-f.kb[1])); }
          gaps.push(m); }
      }
      rows.push({ side, bl, gaps });
    }
    // bone length drift: min vs max across the whole cycle
    const drift = [];
    for (const r of rows) for (const k in r.bl) { const v = r.bl[k];
      const mn = Math.min(...v), mx = Math.max(...v);
      if (mx > 0.5 && (mx-mn)/mx > 0.18) drift.push(k+':'+r.side+' '+mn.toFixed(1)+'-'+mx.toFixed(1)); }
    const gmin = Math.min(...rows.flatMap(r=>r.gaps.length?[Math.min(...r.gaps)]:[1e9]));
    res.push({ id: ex.id, drift, gmin: gmin>1e8 ? null : +gmin.toFixed(1) });
  }
  return res;
})()`, ctx);
const R = ctx.R;
console.log('=== BONE-LENGTH DRIFT >18% across a cycle (was: limbs collapsing) ===');
for (const r of R) if (r.drift.length) console.log(r.id.padEnd(13), r.drift.join('  '));
console.log('\n=== CLOSEST WRIST->BELL over a cycle (px) ===');
console.log(R.map(r=>r.id+' '+r.gmin).join('  '));
