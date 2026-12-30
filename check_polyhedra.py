#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Validate netlib polyhedra files.   usage: check_polyhedra.py [-v] DIR_or_FILE ...

For each file it checks, independently of FreeCAD (numpy only):
  format : counts match headers, indices in range, numeric value agrees with [symbolic] value
  solid  : faces from :solid are planar, every edge shared by exactly 2 faces -> closed shell
  net    : faces planar in z=0, hinges join a genuinely common edge, hinges form a spanning tree
  fold   : net folded through the :hinges dihedrals closes up into a closed shell
  overlap: no two net faces overlap in the plane
  sides  : side s of net face f is side s of solid face f; hinge angles equal the solid's dihedrals
  match  : folded net and :solid are congruent (sorted vertex distance matrix + face sizes)
Solids that touch themselves along edges (137, 138) are split into their component shells.
"""
import sys, re, math, os
from collections import Counter, defaultdict, deque
import numpy as np

TOL = 1e-4      # for recognising coincident points, relative to the mean edge length
FINE = 1e-8     # required accuracy of coordinates and angles

def read_sections(path):
    secs, order, cur = {}, [], None
    for line in open(path):
        line = line.rstrip('\n')
        if line.startswith(':'):
            cur = line[1:].strip()
            if cur == 'EOF':
                break
            secs[cur] = []
            order.append(cur)
        elif cur is not None:
            secs[cur].append(line)
    return secs, order

def sym(expr):
    return eval(expr, {'__builtins__': {}}, {'sqrt': math.sqrt, 'cos': math.cos, 'sin': math.sin,
                'tan': math.tan, 'PI': math.pi, 'pi': math.pi, 'arccos': math.acos, 'arcsin': math.asin, 'atan': math.atan})

def parse(path):
    """returns dict: name, number, V, nsolid0, net, solid, hinges, dih, problems"""
    s, order = read_sections(path)
    p, d = [], {'secs': s, 'order': order}
    d['name'] = s['name'][0]
    d['number'] = int(s['number'][0])
    lines = [l for l in s['vertices'] if l.strip()]
    h = [int(x) for x in lines[0].split()]
    V = []
    for i, l in enumerate(lines[1:]):
        toks = re.findall(r'(\S+?)(?:\[(.*?)\])?(?=\s|$)', l.strip())
        row = [float(a) for a, _ in toks]
        if len(row) != 3:
            p.append(f'format: vertex {i} has {len(row)} coordinates')
        for a, b in toks:
            if b:
                try:
                    e = sym(b)
                    if abs(e - float(a)) > 1e-6:
                        p.append(f'format: vertex {i} value {a} != [{b}]={e:.9g}')
                except Exception as ex:
                    p.append(f'format: vertex {i} cannot evaluate [{b}]')
        V.append(row)
    d['V'] = np.array(V)
    if h[0] != len(V):
        p.append(f'format: vertices header {h[0]} != {len(V)} rows')
    d['n0'] = h[1] if len(h) > 1 else None
    for k in ('net', 'solid'):
        d[k] = None
        if k in s:
            rows = [[int(x) for x in l.split()] for l in s[k] if l.strip()]
            hd, rows = rows[0], rows[1:]
            if hd[0] != len(rows):
                p.append(f'format: {k} header {hd[0]} faces != {len(rows)} rows')
            for i, r in enumerate(rows):
                if r[0] != len(r) - 1:
                    p.append(f'format: {k} face {i} count {r[0]} != {len(r)-1}')
                if len(set(r[1:])) != len(r) - 1:
                    p.append(f'format: {k} face {i} repeats a vertex')
                if max(r[1:]) >= len(V):
                    p.append(f'format: {k} face {i} index out of range')
            if rows and hd[1] != max(r[0] for r in rows):
                p.append(f'format: {k} header max sides {hd[1]} != {max(r[0] for r in rows)}')
            d[k] = [r[1:] for r in rows]
        else:
            p.append(f'format: no :{k} section')
    for k in ('hinges', 'dih'):
        d[k] = None
        if k in s:
            rows = [l.split() for l in s[k] if l.strip()]
            if int(rows[0][0]) != len(rows) - 1:
                p.append(f'format: {k} header {rows[0][0]} != {len(rows)-1} rows')
            n = 4 if k == 'hinges' else 3
            d[k] = [tuple(int(x) for x in r[:n]) + (float(r[n].split('[')[0]),) for r in rows[1:]]
    if d['hinges'] is None:
        p.append('format: no :hinges section')
    d['problems'] = p
    return d

def newell(P):
    n = np.zeros(3)
    for a, b in zip(P, np.roll(P, -1, 0)):
        n += np.cross(a, b)
    return n

def planarity(P):
    c = P - P.mean(0)
    return np.linalg.svd(c)[1][-1] if len(P) > 3 else 0.0

def edgelens(P):
    return np.linalg.norm(np.roll(P, -1, 0) - P, axis=1)

def merge(P, tol):
    """cluster coincident points -> (labels, reps)"""
    reps, lab = [], []
    for q in P:
        for i, r in enumerate(reps):
            if np.linalg.norm(q - r) < tol:
                lab.append(i); break
        else:
            lab.append(len(reps)); reps.append(q)
    return lab, np.array(reps)

def shell_check(faces):
    """edge census of index faces -> (list of problems, consistent orientation?)"""
    und, dirn = Counter(), Counter()
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            und[frozenset((a, b))] += 1; dirn[(a, b)] += 1
    bad = {tuple(sorted(e)): c for e, c in und.items() if c != 2}
    out = []
    if bad:
        c = Counter(bad.values())
        out.append('open/non-manifold: ' + ', '.join(f'{n} edges used {k}x' for k, n in sorted(c.items())))
    return out, all(v == 1 for v in dirn.values()), len(und), bad

def split_shells(V, faces):
    """Separate a surface that touches itself along edges into closed 2-manifold shells.
    Faces must be oriented outward.  At an edge used 2k times, faces bounding the same wedge of
    material belong together.  Returns a list of lists of face numbers (one list if manifold)."""
    use = defaultdict(list)
    for i, f in enumerate(faces):
        for a, b in zip(f, f[1:] + f[:1]):
            use[frozenset((a, b))].append((i, a, b))
    if any(len(u) % 2 for u in use.values()): return [list(range(len(faces)))]      # open, cannot split
    comp = list(range(len(faces)))
    def root(i):
        while comp[i] != i: i = comp[i]
        return i
    for u in use.values():
        if len(u) == 2:
            comp[root(u[0][0])] = root(u[1][0]); continue
        t = V[u[0][2]] - V[u[0][1]]; t = t / np.linalg.norm(t); e1 = None; half = []
        for i, a, b in u:
            n = newell(V[faces[i]]); n /= np.linalg.norm(n); d = V[b] - V[a]
            m = np.cross(n, d / np.linalg.norm(d))              # in the face, away from the edge
            if e1 is None: e1 = m; e2 = np.cross(t, e1)
            ang = math.atan2(m @ e2, m @ e1) % (2 * math.pi)
            half.append((ang, -1 if np.cross(t, m) @ n > 0 else 1, i))   # direction to turn into material
        for ang, sgn, i in half:
            j = min((((x - ang) * sgn) % (2 * math.pi), k) for x, _, k in half if k != i)[1]
            comp[root(i)] = root(j)
    out = defaultdict(list)
    for i in range(len(faces)): out[root(i)].append(i)
    return list(out.values())

def triangulate(P):
    """ear clipping of a simple 2D polygon given CCW"""
    idx, out = list(range(len(P))), []
    cr = lambda a, b, c: (P[b][0]-P[a][0])*(P[c][1]-P[a][1]) - (P[b][1]-P[a][1])*(P[c][0]-P[a][0])
    while len(idx) > 3:
        for k in range(len(idx)):
            a, b, c = idx[k-1], idx[k], idx[(k+1) % len(idx)]
            if cr(a, b, c) > 1e-12 and not any(min(cr(a, b, q), cr(b, c, q), cr(c, a, q)) > -1e-12 for q in idx if q not in (a, b, c)):
                out.append(P[[a, b, c]]); idx.pop(k); break
        else: return None                                        # not a simple polygon (pentagram)
    return out + [P[idx]]

def tri_overlap(A, B, tol):
    for X in (A, B):
        E = np.roll(X, -1, 0) - X; N = np.c_[E[:, 1], -E[:, 0]]; N = N / np.linalg.norm(N, axis=1)[:, None]
        a, b = A @ N.T, B @ N.T
        if (np.minimum(a.max(0), b.max(0)) - np.maximum(a.min(0), b.min(0))).min() < tol: return False
    return True

def net_overlaps(d, L):
    T, bad, out = [], [], set()
    for i, f in enumerate(d['net']):
        t = triangulate(d['V'][f][:, :2])
        if t is None: bad.append(i)
        else: T += [(i, x, x.min(0), x.max(0)) for x in t]
    for k, (i, A, lo, hi) in enumerate(T):
        for j, B, lo2, hi2 in T[k+1:]:
            if i != j and (lo < hi2).all() and (lo2 < hi).all() and tri_overlap(A, B, 1e-5 * L): out.add((i, j))
    return bad, sorted(out)

def volume(V, faces):
    t = 0
    for f in faces:
        for i in range(1, len(f) - 1):
            t += np.dot(V[f[0]], np.cross(V[f[i]], V[f[i + 1]])) / 6
    return t

def rot_about(p, axis, ang):
    a = axis / np.linalg.norm(axis)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    R = np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K
    M = np.eye(4); M[:3, :3] = R; M[:3, 3] = p - R @ p
    return M

def fold(d):
    """place every net face by folding along hinges.  returns (list of Nx3 arrays, problems)"""
    V, net, p = d['V'], d['net'], []
    adj = defaultdict(list)
    for hi, (f1, s1, f2, s2, ang) in enumerate(d['hinges']):
        if max(f1, f2) >= len(net) or s1 >= len(net[f1]) or s2 >= len(net[f2]):
            p.append(f'net: hinge {hi} ({f1} {s1} {f2} {s2}) refers to a missing face/side'); continue
        e1 = (net[f1][s1], net[f1][(s1 + 1) % len(net[f1])])
        e2 = (net[f2][s2], net[f2][(s2 + 1) % len(net[f2])])
        if set(e1) != set(e2):
            p.append(f'net: hinge {hi} ({f1} {s1} {f2} {s2}) sides are different edges {e1} {e2}'); continue
        adj[f1].append((f2, e1, ang)); adj[f2].append((f1, e2, ang))
    if len(d['hinges']) != len(net) - 1:
        p.append(f"net: {len(d['hinges'])} hinges for {len(net)} faces")
    T = {0: np.eye(4)}
    q = deque([0])
    while q:
        f = q.popleft()
        s = np.sign(newell(V[net[f]])[2])
        for g, (a, b), ang in adj[f]:
            if g in T: continue
            # nets are drawn as seen from OUTSIDE the solid, so neighbours tilt away from the viewer
            axis = (V[b] - V[a]) * s
            T[g] = T[f] @ rot_about(V[a], axis, math.pi - ang)
            q.append(g)
    if len(T) != len(net):
        p.append(f'net: only {len(T)} of {len(net)} faces connected by hinges')
        return None, p
    return [(np.c_[V[f], np.ones(len(f))] @ T[i].T)[:, :3] for i, f in enumerate(net)], p

def dihedrals_of(V, faces):
    """interior dihedral at every manifold edge of an outward oriented shell"""
    use = defaultdict(list)
    for i, f in enumerate(faces):
        for a, b in zip(f, f[1:] + f[:1]):
            use[frozenset((a, b))].append((i, a, b))
    N = [newell(V[f]) for f in faces]; N = [n / np.linalg.norm(n) for n in N]
    out = {}
    for e, u in use.items():
        if len(u) == 2 and u[0][1] == u[1][2]:
            (i, a, b), (j, _, _) = u
            t = V[b] - V[a]; t /= np.linalg.norm(t)
            out[(i, j)] = math.pi - math.atan2(np.dot(np.cross(N[i], N[j]), t), np.dot(N[i], N[j]))
    return out

def signature(V, faces):
    D = np.sort(np.linalg.norm(V[:, None] - V[None], axis=2), axis=None)
    return D, Counter(len(f) for f in faces)

def analyse(path):
    d = parse(path); p = list(d['problems']); V = d['V']
    d['fold'] = d['S'] = None
    L = 1.0
    if d['net']:
        L = np.mean(np.concatenate([edgelens(V[f]) for f in d['net']]))
        for i, f in enumerate(d['net']):
            if np.abs(V[f][:, 2]).max() > TOL * L:
                p.append(f'net: face {i} not in the z=0 plane')
        sg = Counter(int(np.sign(newell(V[f])[2])) for f in d['net'])
        if len(sg) > 1: p.append(f'net: mixed face orientation {dict(sg)}')
    if d['solid']:
        faces = d['solid']
        used = sorted({i for f in faces for i in f})
        if d['n0'] is not None and used[0] < d['n0']:
            p.append(f"solid: uses net vertices (index {used[0]} < {d['n0']})")
        unused = set(range(d['n0'] or 0, len(V))) - set(used)
        if unused: p.append(f'solid: unused vertices {sorted(unused)}')
        LS = np.mean(np.concatenate([edgelens(V[f]) for f in faces]))
        for i, f in enumerate(faces):
            e = planarity(V[f])
            if e > FINE * LS: p.append(f'solid: face {i} non-planar by {e/LS:.2g}')
        lab, reps = merge(V[used], TOL * LS)
        if len(reps) != len(used): p.append(f'solid: {len(used)-len(reps)} coincident vertices')
        m = dict(zip(used, lab)); F = [[m[i] for i in f] for f in faces]
        sp, orient, ne, bad = shell_check(F)
        p += ['solid: ' + x for x in sp]
        if sp:
            parts = split_shells(reps, F)
            if len(parts) > 1 and all(shell_check([F[i] for i in q])[:2] == ([], True) for q in parts):
                sp = []; orient = True; d['parts'] = len(parts); p = [x for x in p if 'non-manifold' not in x]
        if not sp and not orient: p.append('solid: inconsistent face orientation')
        d['S'] = (reps, F, not sp, LS); d['chi_s'] = len(reps) - ne + len(F)
        if not sp and orient: d['vol_s'] = volume(reps, F) / LS**3
    if d['net'] and d['hinges']:
        P, q = fold(d); p += q
        if P:
            best = None
            lab, reps = merge(np.vstack(P), 100 * TOL * L)
            F, k = [], 0
            for x in P:
                F.append(lab[k:k + len(x)]); k += len(x)
            sp, orient, ne, bad = shell_check(F)
            if sp:
                parts = split_shells(reps, F)
                if len(parts) > 1 and all(shell_check([F[i] for i in q])[:2] == ([], True) for q in parts): sp = []; orient = True
            tight = max(np.linalg.norm(a - reps[l]) for a, l in zip(np.vstack(P), lab)) / L
            p += ['fold: ' + x for x in sp]
            if not sp and tight > FINE: p.append(f'fold: closes only to {tight:.2g}')
            if not sp and not orient: p.append('fold: inconsistent face orientation')
            d['fold'] = (reps, F, not sp, L); d['chi_f'] = len(reps) - ne + len(F)
            if not sp and orient: d['vol_f'] = volume(reps, F) / L**3
    if d['solid'] and (d['number'] < 5 or 9 <= d['number'] < 32 or 45 <= d['number'] < 137):    # regular faces
        e = np.concatenate([edgelens(V[f]) for f in d['solid']]); LS = e.mean()
        u = max(np.ptp(e), max(np.ptp(np.linalg.norm(V[f] - V[f].mean(0), axis=1)) for f in d['solid'])) / LS
        if u > FINE: p.append(f'solid: faces are not regular polygons, by {u:.2g}')
    if d['net']:
        bad, ov = net_overlaps(d, L)
        if bad: p.append(f'overlap: {len(bad)} self-crossing net faces')
        if ov: p.append(f'overlap: {len(ov)} pairs of net faces overlap, e.g. {ov[:3]}')
    if d['S'] and d['net'] and d['hinges']:
        S = d['S'][1]; R = d['S'][0]; bad = off = 0
        for f, g, h in zip(S, d['net'], range(len(S))):
            if len(f) != len(g) or np.abs(edgelens(R[f]) / d['S'][3] - edgelens(V[g]) / L).max() > FINE: bad += 1
        for f1, s1, f2, s2, ang in d['hinges']:
            if max(f1, f2) >= len(S) or s1 >= len(S[f1]) or s2 >= len(S[f2]): bad += 1; continue
            a, b = S[f1][s1], S[f1][(s1+1) % len(S[f1])]
            if (S[f2][s2], S[f2][(s2+1) % len(S[f2])]) != (b, a): bad += 1; continue
            n1, n2 = newell(R[S[f1]]), newell(R[S[f2]]); t = R[b] - R[a]
            x = math.pi - math.atan2(np.cross(n1, n2) @ t / np.linalg.norm(t), n1 @ n2)
            off = max(off, abs((x - ang + math.pi) % (2*math.pi) - math.pi))
        if bad: p.append(f'sides: {bad} faces/hinges where net and solid numbering disagree')
        if off > FINE: p.append(f'sides: hinge angle differs from solid dihedral by up to {off:.2g}')
    if d['S'] and d['fold'] and d['S'][2] and d['fold'][2]:
        A, a = signature(*d['S'][:2]); B, b = signature(*d['fold'][:2])
        if a != b: p.append(f'match: face sizes differ solid {dict(a)} fold {dict(b)}')
        elif len(A) != len(B): p.append(f'match: vertex counts differ solid {len(d["S"][0])} fold {len(d["fold"][0])}')
        else:
            e = np.abs(A / A[-1] - B / B[-1]).max()
            if e > FINE: p.append(f'match: solid and folded net not similar ({e:.2g})')
            r = d['S'][3] / d['fold'][3]
            if abs(r - 1) > FINE: p.append(f'match: solid scale is {r:.6g} x net')
    d['problems'] = p
    return d

if __name__ == '__main__':
    verbose = '-v' in sys.argv
    paths = []
    for a in [x for x in sys.argv[1:] if x != '-v']:
        paths += [os.path.join(a, f) for f in os.listdir(a) if re.fullmatch(r'poly\d+\.txt', f)] if os.path.isdir(a) else [a]
    paths.sort(key=lambda f: int(re.search(r'poly(\d+)', os.path.basename(f)).group(1)))
    ok = bad = 0  # bad: anything but the unavoidable overlaps of the nets of 139-141
    for path in paths:
        try:
            d = analyse(path)
        except Exception as ex:
            bad += 1
            print(f'{os.path.basename(path)}: CRASH {type(ex).__name__} {ex}'); continue
        if not d['problems']: ok += 1
        known = d['number'] in (139, 140, 141)
        bad += any(not (known and x.startswith('overlap')) for x in d['problems'])
        if d['problems'] or verbose:
            print(f"{d['number']:3d} {d['name']}  [solid chi={d.get('chi_s')} vol={d.get('vol_s', float('nan')):.6g}; fold chi={d.get('chi_f')} vol={d.get('vol_f', float('nan')):.6g}]")
            q = d['problems']
            for x in (q if verbose else q[:6]): print('      ' + x)
            if len(q) > 6 and not verbose: print(f'      ... {len(q)-6} more')
    print(f'{ok} of {len(paths)} files have no problems')
    sys.exit(1 if bad or not paths else 0)
