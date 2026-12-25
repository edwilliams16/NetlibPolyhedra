#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Build the corrected data set:   fix_polyhedra.py SRC_DIR DST_DIR
Every file is copied; only sections with a demonstrable defect are rewritten, and each rewritten
file says what was changed in its :comment section.  Needs numpy; uses check_polyhedra.py.
The data come from https://netlib.org/polyhedra: see README.md for credits.
"""
import sys, os, math, random, re
from collections import defaultdict, Counter
import numpy as np
from check_polyhedra import (parse, read_sections, newell, edgelens, planarity, fold, merge, sym,
                             dihedrals_of, volume, shell_check, triangulate, net_overlaps)

REGULAR = set(range(0, 5)) | set(range(9, 32)) | set(range(45, 137))   # all faces regular polygons
STAR = (5, 6, 7, 8)
# Their nets overlap when laid flat, but fold correctly and are kept.  Exhaustive enumeration shows no
# one-piece non-overlapping net of whole facets exists for 139 and 141 (a chain of facets reaches at
# most 20 of 72 and 90 of 180); for 140 long searches never got beyond 61 of 72.
OVERLAPPING = (139, 140, 141)
GOOD = 1e-10           # relative accuracy we want

# ---------------------------------------------------------------- geometry
def polish(V, F, L):
    """Gauss-Newton: move vertices until every face is a regular polygon of side L"""
    V = V.copy(); n = len(V)
    for it in range(50):
        J, r = [], []
        for f in F:
            k = len(f); c2 = 2 * math.cos(2 * math.pi / k)
            for i in range(k):
                a, b = f[i], f[(i + 1) % k]
                d = V[b] - V[a]; l = np.linalg.norm(d)
                row = np.zeros((n, 3)); row[b] = d / l; row[a] = -d / l
                J.append(row.ravel()); r.append(l - L)
                if k > 3:              # diagonal over two sides: without it a square may become a rhombus
                    e = f[(i + 2) % k]; d = V[e] - V[a]; l = np.linalg.norm(d)
                    row = np.zeros((n, 3)); row[e] = d / l; row[a] = -d / l
                    J.append(row.ravel()); r.append(l - 2 * L * math.cos(math.pi / k))
                    # x[i-1] + x[i+1] - 2c = 2cos(2pi/k) (x[i] - c)
                    w = np.zeros(n); w[f[i - 1]] += 1; w[f[(i + 1) % k]] += 1; w[f[i]] -= c2
                    w[f] += (c2 - 2) / k
                    for ax in range(3):
                        row = np.zeros((n, 3)); row[:, ax] = w
                        J.append(row.ravel()); r.append(w @ V[:, ax])
        r = np.array(r)
        if np.abs(r).max() < 2e-15 * max(1, np.abs(V).max()): break
        step = np.linalg.lstsq(np.array(J), -r, rcond=1e-9)[0].reshape(n, 3)
        V += step
        if np.abs(step).max() < 1e-15: break
    assert np.abs(r).max() < 1e-12 * max(1, np.abs(V).max()), np.abs(r).max()
    return V

def hinge_angle(V, F, f1, f2, a, b):
    """interior dihedral in (0, 2pi) across edge a->b of outward oriented f1"""
    n1, n2 = newell(V[F[f1]]), newell(V[F[f2]])
    t = V[b] - V[a]
    t = t / np.linalg.norm(t); n1 = n1 / np.linalg.norm(n1); n2 = n2 / np.linalg.norm(n2)
    return math.pi - math.atan2(np.cross(n1, n2) @ t, n1 @ n2)

def cut(P, n, c):
    """split convex 2D polygon by the line n.x = c -> list of 1 or 2 polygons"""
    h = P @ n - c; e = 1e-7
    if h.max() < e or h.min() > -e: return [P]
    A, B = [], []
    for i in range(len(P)):
        j = (i + 1) % len(P)
        if h[i] > -e: A.append(P[i])
        if h[i] < e: B.append(P[i])
        if (h[i] > e and h[j] < -e) or (h[i] < -e and h[j] > e):
            x = P[i] + (P[j] - P[i]) * h[i] / (h[i] - h[j]); A.append(x); B.append(x)
    return [np.array(A), np.array(B)]

def star_surface(V, F):
    """visible (outer) surface of a self-intersecting polyhedron as maximal coplanar polygons.
    Each face plane is cut by all the others into convex cells; a cell is visible if the winding
    number is zero on exactly one side of it."""
    planes = []
    for f in F:
        n = newell(V[f]); n /= np.linalg.norm(n); planes.append((n, n @ V[f[0]]))
    T = np.array([(V[f].mean(0), V[f[i]], V[f[(i + 1) % len(f)]]) for f in F for i in range(len(f))])
    def winding(q):
        a, b, c = (T[:, i] - q for i in range(3))
        la, lb, lc = (np.linalg.norm(x, axis=1) for x in (a, b, c))
        num = np.einsum('ij,ij->i', a, np.cross(b, c))
        den = la*lb*lc + (a*b).sum(1)*lc + (b*c).sum(1)*la + (c*a).sum(1)*lb
        return round(2 * np.arctan2(num, den).sum() / (4 * math.pi))
    size = np.ptp(V, axis=0).max(); cells = []
    for f, (n, d) in zip(F, planes):
        u = V[f[1]] - V[f[0]]; u /= np.linalg.norm(u); w = np.cross(n, u); o = V[f].mean(0)
        P = np.c_[(V[f] - o) @ u, (V[f] - o) @ w]
        parts = [P[np.argsort(np.arctan2(P[:, 1], P[:, 0]))]]            # convex hull of the face
        lines = [(np.array([m @ u, m @ w]), e - m @ o) for m, e in planes if abs(m @ n) < 1 - 1e-9]
        for g, c in lines:
            k = np.linalg.norm(g); parts = [y for x in parts for y in cut(x, g / k, c / k)]
        for x in parts:
            Q = o + np.outer(x[:, 0], u) + np.outer(x[:, 1], w); q = Q.mean(0)
            out, inn = winding(q + 1e-5*size*n), winding(q - 1e-5*size*n)
            if (out == 0) != (inn == 0): cells.append((len(cells), tuple(n if out == 0 else -n), Q if out == 0 else Q[::-1]))
    lab, reps = merge(np.vstack([c[2] for c in cells]), 1e-5 * size)
    # unite coplanar cells that share an edge
    idx, k = [], 0
    for _, _, Q in cells: idx.append(lab[k:k+len(Q)]); k += len(Q)
    owner = {(a, b): i for i, f in enumerate(idx) for a, b in zip(f, f[1:] + f[:1])}
    comp = list(range(len(cells)))
    def root(i):
        while comp[i] != i: i = comp[i]
        return i
    for (a, b), i in owner.items():
        j = owner.get((b, a))
        if j is not None and np.dot(cells[i][1], cells[j][1]) > 1 - 1e-9: comp[root(i)] = root(j)
    groups = defaultdict(list)
    for i in range(len(cells)): groups[root(i)].append(i)
    G = []
    for g in groups.values():
        E = {(a, b) for i in g for a, b in zip(idx[i], idx[i][1:] + idx[i][:1])}
        nxt = {a: b for a, b in E if (b, a) not in E}
        loop = [min(nxt)]
        while nxt[loop[-1]] != loop[0]: loop.append(nxt[loop[-1]])
        assert len(loop) == len(nxt), 'facet is not a simple polygon'
        X = reps[loop]; m = len(loop)
        G.append([loop[i] for i in range(m) if np.linalg.norm(np.cross(X[i] - X[i-1], X[(i+1) % m] - X[i])) > 1e-6 * size**2])
    used = sorted({i for f in G for i in f}); G = [[used.index(i) for i in f] for f in G]; W = reps[used].copy()
    for i, p in enumerate(W):         # put each vertex exactly on the original planes through it
        on = [(n, d) for n, d in planes if abs(n @ p - d) < 1e-6 * size]
        W[i] = np.linalg.lstsq(np.array([x[0] for x in on]), np.array([x[1] for x in on]), rcond=1e-6)[0]
    return W, G

# ---------------------------------------------------------------- unfolding
def flat(P):
    """isometric copy of a planar 3D polygon in 2D, CCW seen from outside, first side on +x"""
    n = newell(P); n /= np.linalg.norm(n)
    u = P[1] - P[0]; u /= np.linalg.norm(u); w = np.cross(n, u)
    return np.c_[(P - P[0]) @ u, (P - P[0]) @ w]

def overlap(A, B):
    """do two convex polygons share interior?"""
    for X in (A, B):
        E = np.roll(X, -1, 0) - X
        N = np.c_[E[:, 1], -E[:, 0]]; N = N / np.linalg.norm(N, axis=1)[:, None]
        a = A @ N.T; b = B @ N.T
        if (np.minimum(a.max(0), b.max(0)) - np.maximum(a.min(0), b.min(0))).min() < 1e-6: return False
    return True

class Unfolder:
    def __init__(self, V, F, seed=0):
        self.V, self.F, self.rng = V, F, random.Random(seed)
        self.flat = [flat(V[f]) for f in F]
        self.tri = []                                       # convex pieces of each face, as index lists
        for P in self.flat:
            E = np.roll(P, -1, 0) - P; G = np.roll(E, -1, 0)
            if (E[:, 0]*G[:, 1] - E[:, 1]*G[:, 0]).min() > 0: self.tri.append([list(range(len(P)))]); continue
            self.tri.append([[int(np.abs(P - q).sum(1).argmin()) for q in t] for t in triangulate(P)])
        use = defaultdict(list)
        for i, f in enumerate(F):
            for s in range(len(f)): use[frozenset((f[s], f[(s+1) % len(f)]))].append((i, s))
        self.nbr = {}
        for u in use.values():
            assert len(u) == 2, 'not a closed manifold'
            self.nbr[u[0]] = u[1]; self.nbr[u[1]] = u[0]

    def at(self, group, pos, f, s, g, t):
        """layout of `group` (dict face->2D pts) moved so that side t of g meets side s of placed f"""
        P = pos[f]; a, b = P[s], P[(s+1) % len(P)]
        Q = group[g]; c, d = Q[(t+1) % len(Q)], Q[t]        # c->a, d->b
        z = complex(*(b - a)) / complex(*(d - c)); z /= abs(z)
        R = np.array([[z.real, -z.imag], [z.imag, z.real]])
        return {k: (X - c) @ R.T + a for k, X in group.items()}

    def clash(self, new, pos, joint):
        """faces of pos that new overlaps or abuts along an unhinged edge"""
        bad = set()
        for g, Q in new.items():
            cq = Q.mean(0); rq = np.linalg.norm(Q - cq, axis=1).max()
            for h, P in pos.items():
                cp = P.mean(0); rp = np.linalg.norm(P - cp, axis=1).max()
                if np.hypot(*(cp - cq)) > rp + rq + 1e-6: continue
                if any(overlap(P[a], Q[b]) for a in self.tri[h] for b in self.tri[g]): bad.add(h); continue
                for i in range(len(Q)):
                    for j in range(len(P)):
                        if (h, j, g, i) != joint and np.abs(Q[i] - P[(j+1) % len(P)]).max() < 1e-5 \
                                and np.abs(Q[(i+1) % len(Q)] - P[j]).max() < 1e-5: bad.add(h)
        return bad

    def attach(self, groups, base):
        """rigidly join pre-built groups to the base group; returns (positions, new hinges) or None"""
        pos = dict(groups[base]); left = [g for i, g in enumerate(groups) if i != base]; hinges = []
        while left:
            best = None
            for gi, grp in enumerate(left):
                for g in grp:
                    for t in range(len(self.F[g])):
                        f, s = self.nbr[g, t]
                        if f not in pos: continue
                        new = self.at(grp, pos, f, s, g, t)
                        if self.clash(new, pos, (f, s, g, t)): continue
                        A = np.vstack(list(pos.values()) + list(new.values()))
                        score = (-len(grp), np.prod(np.ptp(A, axis=0)), self.rng.random())
                        if best is None or score < best[0]: best = (score, gi, new, (f, s, g, t))
            if best is None: return None
            _, gi, new, h = best
            pos.update(new); hinges.append(h); left.pop(gi)
        return pos, hinges

    def search(self, root=0, rounds=20000):
        """unfold everything from scratch, with eviction of overlapping branches when stuck"""
        rng = self.rng; n = len(self.F)
        pos = {root: self.flat[root]}; parent = {root: None}
        def grow():
            fr = [(f, s) for f in pos for s in range(len(self.F[f]))]
            q = 0
            order = fr if len(pos) == 1 else rng.sample(fr, len(fr))
            while q < len(order):
                f, s = order[q]; q += 1
                g, t = self.nbr[f, s]
                if g in pos: continue
                new = self.at({g: self.flat[g]}, pos, f, s, g, t)
                if self.clash(new, pos, (f, s, g, t)): continue
                pos.update(new); parent[g] = (f, s, g, t)
                order += [(g, x) for x in range(len(self.F[g]))]
        def drop(bad):
            bad = set(bad)
            while True:
                more = {g for g, p in parent.items() if p and p[0] in bad and g not in bad}
                if not more: break
                bad |= more
            for g in bad: pos.pop(g, None); parent.pop(g, None)
        grow(); best = len(pos)
        cur = (dict(pos), dict(parent))
        for r in range(rounds):
            if len(pos) == n: break
            u = rng.choice([i for i in range(n) if i not in pos])
            opts = [(self.nbr[u, t], t) for t in range(len(self.F[u])) if self.nbr[u, t][0] in pos]
            if opts:
                (f, s), t = rng.choice(opts)
                new = self.at({u: self.flat[u]}, pos, f, s, u, t)
                bad = self.clash(new, pos, (f, s, u, t))
                anc = set(); x = f                 # never evict our own support
                while x is not None: anc.add(x); x = parent[x][0] if parent[x] else None
                if not (bad & anc):
                    drop(bad); pos.update(new); parent[u] = (f, s, u, t)
            grow()
            if len(pos) >= len(cur[0]) - (1 if rng.random() < .1 else 0): cur = (dict(pos), dict(parent))
            else: pos.clear(); pos.update(cur[0]); parent.clear(); parent.update(cur[1])
        if len(pos) < n: return None
        return pos, [p for p in parent.values() if p]

# ---------------------------------------------------------------- writing
num = lambda x: repr(float(round(x, 16)) + 0.0) if abs(x) > 5e-16 else '0'

def write(path, d, note, net=None, hinges=None, netV=None, solid=None, solidV=None, dih=None, patch=None):
    """netV / solidV : list of ready-made text lines"""
    s, order = d['secs'], list(d['order'])
    if patch: s = {**s, **patch}
    if net is None and d['net']: net = d['net']
    if solid is None: solid = d['solid']
    vl = [l for l in s['vertices'] if l.strip()][1:]; n0 = d['n0'] or 0
    netV = vl[:n0] if netV is None else netV
    solidV = vl[n0:] if solidV is None else solidV
    base = min(i for f in solid for i in f)
    if base: solid = [[i - base for i in f] for f in solid]           # 0-based within solidV
    face = lambda F, o=0: [f'{len(F)} {max(map(len, F))}'] + [' '.join(map(str, [len(f)] + [i + o for i in f])) for f in F]
    s = dict(s); s['net'] = face(net); s['solid'] = face(solid, len(netV))
    if hinges is not None:
        s['hinges'] = [str(len(hinges))] + [' '.join(map(str, h[:4])) + ' ' + repr(float(h[4])) for h in hinges]
    if dih is not None: s['dih'] = dih
    s['vertices'] = [f'{len(netV)+len(solidV)} {len(netV)}'] + netV + solidV
    s['comment'] = s.get('comment', []) + ['Corrected Dec 2026: ' + '; '.join(note)]
    std = ['name', 'number', 'comment', 'symbol', 'dual', 'sfaces', 'svertices', 'net', 'solid', 'hinges', 'dih']
    order = [k for k in std if k in s] + [k for k in order if k not in std and k != 'vertices'] + ['vertices']
    with open(path, 'w') as f:
        for k in order: f.write(f':{k}\n' + ''.join(l + '\n' for l in s[k]))
        f.write(':EOF\n')

def net_lines(pos, F, old):
    """2D layout -> (net faces, vertex lines); coordinates already present in `old` keep their exact text"""
    P = np.vstack([pos[i] for i in range(len(F))])
    lab, reps = merge(P, 1e-5)
    oldxy = np.array([[float(re.split(r'\[', t)[0]) for t in l.split()[:2]] for l in old]) if old else np.zeros((0, 2))
    lines, key = [], []
    for r in reps:
        k = np.where(np.abs(oldxy - r).max(1) < 1e-6)[0] if len(oldxy) else []
        if len(k): lines.append(old[k[0]]); key.append((0, k[0], 0))
        else: lines.append(f'{num(r[0])} {num(r[1])} 0'); key.append((1, round(r[0], 6), round(r[1], 6)))
    o = sorted(range(len(reps)), key=lambda i: key[i]); inv = {j: i for i, j in enumerate(o)}
    net, k = [], 0
    for f in F: net.append([inv[l] for l in lab[k:k+len(f)]]); k += len(f)
    return net, [lines[i] for i in o]

def make_dih(V, F):
    """distinct dihedrals grouped by face sizes, in netlib layout"""
    g = []
    for (i, j), a in dihedrals_of(V, F).items():
        k = tuple(sorted((len(F[i]), len(F[j]))))
        for x in g:
            if x[0] == k and abs(x[1] - a) < 1e-7: x[2] += 1; break
        else: g.append([k, a, 1])
    g.sort(key=lambda x: (x[0], -x[1]))
    return [str(len(g))] + [f'{n} {k[0]} {k[1]} {a!r}' for k, a, n in g]

def dih_ok(d, V, F):
    if not d['dih']: return False
    def table(rows):
        t = []
        for n, a, b, v in rows:
            k = tuple(sorted((a, b)))
            for x in t:
                if x[0] == k and abs(x[1] - v) < 1e-7: x[2] += abs(n); break
            else: t.append([k, v, abs(n)])
        return sorted(t)
    A = table(d['dih']); B = table([(1, len(F[i]), len(F[j]), float(a)) for (i, j), a in dihedrals_of(V, F).items()])
    return len(A) == len(B) and all(x[0] == y[0] and x[2] == y[2] and abs(x[1]-y[1]) < 1e-7 for x, y in zip(A, B))

# ---------------------------------------------------------------- per-file repair
def repair(src, dst):
    d = parse(src); i, V, note, kw, patch = d['number'], d['V'], [], {}, {}
    old = [l for l in d['secs']['vertices'] if l.strip()][1:][:d['n0'] or 0]
    base = min(x for f in d['solid'] for x in f)
    SV = V[base:]; F = [[x - base for x in f] for f in d['solid']]
    L = np.mean(np.concatenate([edgelens(V[f]) for f in d['net']])) if d['net'] else 1.0

    # 1. text errors
    for k, a, b in (('name', 'rotunds', 'rotunda'), ('name', 'cupolarontunda', 'cupolarotunda')):
        if a in d['secs'][k][0]: patch[k] = [d['secs'][k][0].replace(a, b)]; note.append('name spelling')
    if i == 29: patch['sfaces'] = ['14 12{3} 2{6}']; note.append('sfaces')
    if i == 7: patch['sfaces'] = ['12 12{5}']; patch['svertices'] = ['20 20(@5 sup 3@)']; note.append('sfaces/svertices counts')
    if i in (137, 138):
        def fixexpr(l):
            out = []
            for t in l.split():
                m = re.fullmatch(r'(\S+?)\[(.*)\]', t)
                if m and abs(sym(m[2]) - float(m[1])) > 1e-6:
                    e = re.sub(r'11$', '1', m[2]); assert abs(sym(e) - float(m[1])) < 1e-6, t
                    t = f'{m[1]}[{e}]'
                out.append(t)
            return ' '.join(out)
        kw['netV'] = [fixexpr(l) for l in old]; note.append('exact expressions (*11 -> *1)')

    # 2. geometry of the solid
    if i in STAR:
        if i == 7: SV, F = great_stellated(L)
        n = len(F); SV, F = star_surface(SV, F)
        note.append(f'the {n} mutually intersecting faces replaced by the {len(F)} visible facets, new net' + (' (old net/solid did not close)' if i == 7 else ''))
    elif i in REGULAR:
        e = np.concatenate([edgelens(SV[f]) for f in F])
        if max(np.ptp(e) / L, abs(e.mean() / L - 1), max(planarity(SV[f]) for f in F) / L,
               max(np.ptp(np.linalg.norm(SV[f] - SV[f].mean(0), axis=1)) for f in F) / L) > GOOD:
            new = polish(SV, F, L); note.append(f'solid vertices refined to full precision (moved up to {np.abs(new-SV).max():.1g})')
            SV = new
    if volume(SV, F) < 0:
        F = [f[:1] + f[:0:-1] for f in F]; note.append('solid faces reoriented outward')
        assert not d['net'], 'side numbering would change'
    if note and not (set(kw) == {'netV'} and len(note) == 1):
        if not np.array_equal(SV, V[base:]): kw['solidV'] = [' '.join(num(x) for x in p) for p in SV]
        kw['solid'] = [list(f) for f in F]
        if 'solidV' in kw: assert min(min(f) for f in F) == 0

    # 3. net and hinges
    if i not in (137, 138):
        edge = lambda f, s: (F[f][s], F[f][(s+1) % len(F[f])])
        keep, hs = [], d['hinges'] or []
        crossed = i not in STAR + OVERLAPPING and d['net'] and net_overlaps(d, L)[1]
        if crossed: note.append(f'old net had {len(crossed)} pairs of overlapping faces')
        if i not in STAR and not crossed and d['net'] and len(d['net']) <= len(F):
            keep = [h for h in hs if h[1] < len(F[h[0]]) and h[3] < len(F[h[2]]) and edge(*h[:2]) == edge(*h[2:4])[::-1]]
        if len(keep) != len(F) - 1:
            U = Unfolder(SV, F, seed=i)
            res = None
            if keep:
                P2 = V[:, :2]; seen = {}; groups = []
                adj = defaultdict(list)
                for h in keep: adj[h[0]].append(h[2]); adj[h[2]].append(h[0])
                for r in range(len(F)):
                    if r in seen: continue
                    comp, st = [], [r]; seen[r] = 1
                    while st:
                        x = st.pop(); comp.append(x)
                        for y in adj[x]:
                            if y not in seen: seen[y] = 1; st.append(y)
                    groups.append({x: P2[d['net'][x]] if x < len(d['net']) else U.flat[x] for x in comp})
                res = U.attach(groups, max(range(len(groups)), key=lambda k: len(groups[k])))
                note.append(f"net: kept {len(keep)} of {len(hs)} hinges, re-attached {len(groups)-1} pieces")
            if res is None:
                for seed in range(200):
                    U = Unfolder(SV, F, seed=seed); root = max(range(len(F)), key=lambda k: len(F[k]))
                    res = U.search(root, 3000)
                    if res: break
                if i not in STAR: note.append('new net')
            assert res, 'no unfolding found'
            pos, new = res
            if not keep:       # tidy: long axis horizontal
                A = np.vstack(list(pos.values())); 
                if np.ptp(A[:, 1]) > np.ptp(A[:, 0]): pos = {k: np.c_[p[:, 1], -p[:, 0]] for k, p in pos.items()}
            kw['net'], kw['netV'] = net_lines(pos, F, old if keep else [])
            keep = sorted([h[:4] for h in keep] + [tuple(h) for h in new])
            kw['solid'] = F
        ang = [hinge_angle(SV, F, h[0], h[2], *edge(*h[:2])) for h in keep]
        if 'net' in kw or max(abs((a - h[4] + math.pi) % (2*math.pi) - math.pi) for a, h in zip(ang, hs)) > GOOD:
            if 'net' not in kw: note.append('hinge angles refined to full precision')
            kw['hinges'] = [tuple(h[:4]) + (a,) for h, a in zip(keep, ang)]
        if (d['dih'] or i in (70, 81)) and not dih_ok(d, SV, F):
            kw['dih'] = make_dih(SV, F); note.append('dih table recomputed')
    if not note:
        open(dst, 'w').write(open(src).read()); return i, d['name'], ['unchanged']
    write(dst, d, note, patch=patch, **kw)
    return i, d['name'], note

def great_stellated(L):
    """{5/2,3} with pentagram side L: vertices of a dodecahedron, one pentagram per icosahedral axis"""
    p = (1 + math.sqrt(5)) / 2
    V = [np.array(v, float) for v in [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]]
    for a in (-1, 1):
        for b in (-1, 1): V += [np.array(v) for v in ((0, a/p, b*p), (a/p, b*p, 0), (b*p, 0, a/p))]
    V = np.array(V); F = []
    ax = [np.array(v) for a in (-1, 1) for b in (-p, p) for v in ((a, 0, b), (b, a, 0), (0, b, a))]
    for n in ax:
        n = n / np.linalg.norm(n); h = V @ n; lv = sorted(set(np.round(h, 6)))
        ring = [k for k in range(20) if abs(h[k] - lv[2]) < 1e-5]        # second ring out from the centre, outer side
        assert len(ring) == 5
        u = V[ring[0]] - n * h[ring[0]]; w = np.cross(n, u)
        ring.sort(key=lambda k: math.atan2(V[k] @ w, V[k] @ u))
        F.append([ring[(2*k) % 5] for k in range(5)])
    V *= L / np.linalg.norm(V[F[0][0]] - V[F[0][1]])
    return V, F

if __name__ == '__main__':
    src, dst = sys.argv[1:3]; os.makedirs(dst, exist_ok=True)
    only = [int(x) for x in sys.argv[3:]] or range(142)
    for i in only:
        n, name, note = repair(f'{src}/poly{i}.txt', f'{dst}/poly{i}.txt')
        if note != ['unchanged']: print(f'{n:3d} {name}: ' + '; '.join(note), flush=True)
