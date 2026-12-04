
import fs from 'node:fs'; import vm from 'node:vm';
const data = fs.readFileSync('js/data.js','utf8');
const app  = fs.readFileSync('js/app.js','utf8');
function slice(src,a,b){const i=src.indexOf(a),j=src.indexOf(b,i); if(i<0||j<0) throw new Error('slice miss '+a); return src.slice(i,j);}
// exact shipped renderer + animation code
const engine = slice(app,'const GROUND','const anim = {') + 'const anim = { ex:null, side:null, t0:0 };\n';
const args = process.argv.slice(2);
const ids = args.filter((a) => !/^\d+$/.test(a));
const N = +(args.find((a) => /^\d+$/.test(a)) || 13);   // phases per cycle
const ctx = vm.createContext({ Math, JSON, console, N, IDS: ids });
vm.runInContext(data + engine + `
globalThis.OUT = (function(){
  const res = [];
  const ghostsOf = (frames, cur, now, ex) => { const o=[]; if(!cur.kb) return o;
    [[100,0.15],[200,0.08]].forEach(([dt,op])=>{ const g=frameAt(frames, now-dt, ex);
      if (g.kb && Math.abs(g.kb[0]-cur.kb[0])+Math.abs(g.kb[1]-cur.kb[1])>4) o.push([g.kb[0],g.kb[1],op]); }); return o; };
  const strip = (s) => s.replace(/^<svg[^>]*>/,'').replace(/<\\/svg>\\s*$/,'');
  for (const ex of EXERCISES) {
    if (IDS.length && !IDS.includes(ex.id)) continue;
    const n = ex.poses.length, seg = ex.seg || 850, cyc = (n-1)*2*seg;
    const frames = [];
    for (let k=0;k<N;k++) {
      const now = (k/N)*cyc;
      const sf = frameAt(ex.poses, now, ex);
      const ff = ex.posesFront ? frameAt(ex.posesFront, now, ex) : null;
      frames.push({ ph: k/N, t: Math.round(now),
        side: strip(renderPose(sf, ex, false, false, now, frameU(ex.poses, now, ex), ghostsOf(ex.poses, sf, now, ex))),
        front: ff ? strip(renderPose(ff, ex, true, false, now, null, ghostsOf(ex.posesFront, ff, now, ex))) : null });
    }
    res.push({ id: ex.id, name: ex.name, seg, cyc, n, frames });
  }
  return res;
})();
`, ctx);
fs.writeFileSync('unsloth-tmp/frames-out.json', JSON.stringify(ctx.OUT));
console.log('wrote', ctx.OUT.length, 'exercises x', N, 'phases');
