#!/usr/bin/env python3
"""Regenerate js/data.js: metadata stays, every pose set is re-emitted from the
3D rig (tools/poses.py + tools/rig.py) so the side and front views can never
disagree.  Motion arrows are re-derived from each exercise's bell path."""
import re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import poses
from rig import build

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def n(v):
    r = round(float(v), 1)
    return str(int(r)) if r == int(r) else ('%.1f' % r)


def nums(vals):
    return ', '.join(n(v) for v in vals)


def frame_lines(fr):
    """One frame -> 4 source lines, indented 6 spaces, no trailing comma."""
    sp = fr['spine']
    kb = ', kb: [%s]' % nums(fr['kb']) if 'kb' in fr else ''
    return [
        '      { head: [%s], spine: [[%s], [%s]],' % (nums(fr['head']), nums(sp[0]), nums(sp[1])),
        '        armsF: [%s], armsB: [%s],' % (nums(fr['armsF']), nums(fr['armsB'])),
        '        legsF: [%s], legsB: [%s],' % (nums(fr['legsF']), nums(fr['legsB'])),
        '        kb: [%s] }' % nums(fr['kb']),
    ]


def parse_meta(path):
    src = open(path).read()
    body = src[src.index('const EXERCISES = ['):]
    body = body[:body.index('\n];')]
    out = []
    for m in re.finditer(r'\n  \{\n(.*?)\n  \}', body, re.S):
        lines = m.group(1).split('\n')
        first = lines[0]
        e = {}
        e['id'] = re.search(r"id: '([^']+)'", first).group(1)
        e['name'] = re.search(r"name: '([^']+)'", first).group(1)
        e['groups'] = re.search(r'groups: (\[[^\]]+\])', first).group(1)
        e['level'] = re.search(r'level: (\d+)', first).group(1)
        seg = re.search(r'seg: (\d+)', first)
        e['seg'] = seg.group(1) if seg else None
        e['unilateral'] = 'unilateral: true' in first
        cue = next((l.strip() for l in lines if l.strip().startswith("cue: '")), None)
        if cue:
            e['cue'] = cue[6:-2] if cue.endswith("',") else cue[6:-1]
        else:
            e['cue'] = None
        out.append(e)
    return out


def arrow(side_frames):
    bells = [f['kb'] for f in side_frames if 'kb' in f]
    if len(bells) < 2:
        return None
    a = bells[0]
    far, ext = -1.0, None
    for b in bells[1:]:
        d = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        if d > far:
            far, ext = d, b
    if ext is None or far < 18:
        return None
    dx, dy = ext[0] - a[0], ext[1] - a[1]
    ln = (dx * dx + dy * dy) ** 0.5
    bow = min(0.15 * ln, 14.0)
    mx, my = (a[0] + ext[0]) / 2.0, (a[1] + ext[1]) / 2.0
    c1 = (mx - dy / ln * bow, my + dx / ln * bow)
    c2 = (mx + dy / ln * bow, my - dx / ln * bow)
    c = c1 if c1[0] <= c2[0] else c2
    return [a, [round(c[0], 1), round(c[1], 1)], [round(ext[0], 1), round(ext[1], 1)]]


HEADER = """/* Swift Swing — exercise database v5 (side + front views, rig-generated)
 * Every pose set is emitted from ONE 3D spec per keyframe (tools/poses.py,
 * solved by tools/rig.py) and projected into BOTH views, so the two angles can
 * never disagree.  Regenerate with:  python3 tools/emit.py
 *
 * Frame fields: head [x,y] · spine [[neck],[hip]] · armsF/armsB & legsF/legsB =
 * one limb each as flat joint coordinates [x1,y1,x2,y2,x3,y3] (shoulder-elbow-
 * wrist / hip-knee-ankle) · kb [x,y] bell center.  220x180 viewBox, ground
 * y=164.  `poses` and `posesFront` always carry the SAME number of keyframes
 * so the two angles animate in sync; more keyframes give smoother loops.
 * Arrows live on the exercise itself so they stay put while the figure moves.
 * `unilateral: true` = single-arm/leg move, the engine deals it as an L then R
 * pair back-to-back.
 */

const EXERCISES = ["""

FOOTER = """];

const GROUPS = [
  { id: 'full', label: 'Full Body' },
  { id: 'upper', label: 'Upper Body' },
  { id: 'lower', label: 'Lower Body' },
  { id: 'core', label: 'Core' }
];
"""


def main():
    metas = parse_meta(os.path.join(ROOT, 'js', 'data.js'))
    missing = [m['id'] for m in metas if m['id'] not in poses.ALL]
    if missing:
        sys.exit('no builders for: %s' % missing)
    chunks = [HEADER]
    for m in metas:
        sps = poses.ALL[m['id']]()
        built = [build(s) for s in sps]
        head = ("    id: '%s', name: '%s', groups: %s, level: %s"
                % (m['id'], m['name'], m['groups'], m['level']))
        if m['seg']:
            head += ', seg: %s' % m['seg']
        if m['unilateral']:
            head += ', unilateral: true'
        L = ['  {', head + ',']
        if m['cue']:
            L.append("    cue: '%s'," % m['cue'])
        ar = arrow([b[0] for b in built])
        if ar:
            L.append('    arrows: [{ from: [%s], ctrl: [%s], to: [%s] }],'
                     % (nums(ar[0]), nums(ar[1]), nums(ar[2])))
        L.append('    poses: [')
        blocks = []
        for b in built:
            blocks.append('\n'.join(frame_lines(b[0])))
        L.append(',\n'.join(blocks))
        L.append('    ],')
        L.append('    posesFront: [')
        blocks = []
        for b in built:
            blocks.append('\n'.join(frame_lines(b[1])))
        L.append(',\n'.join(blocks))
        L.append('    ]')
        L.append('  }')
        chunks.append('\n'.join(L))
    out = chunks[0] + '\n' + ',\n'.join(chunks[1:]) + '\n' + FOOTER
    open(os.path.join(ROOT, 'js', 'data.js'), 'w').write(out)
    print('wrote js/data.js: %d exercises, %d keyframes'
          % (len(metas), sum(len(poses.ALL[m['id']]()) for m in metas)))


if __name__ == '__main__':
    main()
