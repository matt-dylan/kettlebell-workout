"""ASCII preview of a rig frame.

I have no image viewer in this session, so this is how the poses get checked:
the same joint coordinates the SVG renderer consumes, drawn as characters. If a
figure reads wrong here it reads wrong on screen.
"""
import math

CX, CY = 3.6, 7.2          # svg units per character cell (chars are ~2:1 tall)


def _line(g, a, b, ch):
    x0, y0 = a[0] / CX, a[1] / CY
    x1, y1 = b[0] / CX, b[1] / CY
    n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
    for i in range(n + 1):
        t = i / n
        x, y = int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t))
        if 0 <= y < len(g) and 0 <= x < len(g[0]):
            g[y][x] = ch


def _put(g, p, ch, w=1):
    x, y = int(round(p[0] / CX)), int(round(p[1] / CY))
    for dy in range(-(w - 1) // 2, w - w // 2):
        for dx in range(-(w - 1) // 2, w - w // 2 + 1):
            yy, xx = y + dy, x + dx
            if 0 <= yy < len(g) and 0 <= xx < len(g[0]):
                g[yy][xx] = ch


def _limbs(g, flat, faint):
    if not flat:
        return
    pts = [(flat[i], flat[i + 1]) for i in range(0, len(flat), 2)]
    for a, b in zip(pts, pts[1:]):
        _line(g, a, b, '.' if faint else '#')


def show(frame, view='side', width=64):
    g = [[' '] * width for _ in range(int(182 / CY))]
    for r in range(len(g)):                       # ground line
        g[r][0] = g[r][0]
    gy = int(164 / CY)
    if gy < len(g):
        for x in range(width):
            g[gy][x] = '-'
    back = ('legsB', 'armsB')
    for k in back:
        _limbs(g, frame.get(k), True)
    _line(g, frame['spine'][0], frame['spine'][1], '@')
    _put(g, frame['head'], 'O')
    for k in ('legsF', 'armsF'):
        _limbs(g, frame.get(k), False)
    if frame.get('kb'):
        _put(g, frame['kb'], 'K', 3)
    return '\n'.join(''.join(r).rstrip() for r in g)


def pair(side, front, w=52):
    a = show(side, 'side', w)
    b = show(front, 'front', w) if front else ''
    if not b:
        return a
    la, lb = a.split('\n'), b.split('\n')
    n = max(len(la), len(lb))
    out = []
    for i in range(n):
        out.append((la[i] if i < len(la) else '').ljust(w) + ' | ' +
                   (lb[i] if i < len(lb) else ''))
    return '\n'.join(out)
