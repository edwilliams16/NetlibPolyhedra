# SPDX-License-Identifier: LGPL-2.1-or-later
"""Run with:  freecadcmd tests/test_netlib_polyhedron.py   (from the project directory)

Builds every polyhedron by both routes and compares them. Set NUMBERS=0,5,137
to test only those. Raises at the end if anything failed.
"""
import os
import sys
import tempfile

import FreeCAD as App

import freecad

# FreeCAD does both of these for an installed addon
sys.path.insert(0, os.getcwd())
freecad.__path__.insert(0, os.path.join(os.getcwd(), "freecad"))
import freecad.netlib_polyhedra.polyhedron as N

failures: list[str] = []


def check(name, ok, info=""):
    if not ok:
        failures.append(name)
        print("FAIL", name, info, flush=True)


def moments(shape):
    """Invariants of the solids that do not depend on position"""
    parts = shape.Solids
    return sorted((s.Volume, s.Area) + tuple(sorted(s.PrincipalProperties["Moments"])) for s in parts)


numbers = [int(n) for n in os.environ.get("NUMBERS", "").split(",") if n] or list(N.index())
doc = App.newDocument("test")
for n in numbers:
    a = N.make_polyhedron(doc, n, "Faces", 7)
    b = N.make_polyhedron(doc, n, "Net", 7, fold=1)
    count = {137: 4, 138: 8}.get(n, 1)
    for fp in (a, b):
        check(f"{n} {fp.Build} valid", fp.isValid() and fp.Check.startswith("Valid"), fp.Check)
        check(f"{n} {fp.Build} solids", len(fp.Shape.Solids) == count, len(fp.Shape.Solids))
        check(f"{n} {fp.Build} edge", abs(max(e.Length for e in fp.Shape.Edges) - 7) < 1e-6)
    same = all(abs(x - y) < 1e-6 * max(1, abs(x)) for p, q in zip(moments(a.Shape), moments(b.Shape)) for x, y in zip(p, q))
    check(f"{n} both routes agree", same)
    area = a.Shape.Area
    for fold in (0, 0.5, 0.995):
        b.Fold = fold
        b.recompute()
        s = b.Shape
        check(f"{n} fold {fold}", b.isValid() and s.isValid() and abs(s.Area - area) < 1e-6 * area, b.Check)
        check(f"{n} fold {fold} hinges shared",
              len(s.Edges) == sum(len(f.Edges) for f in s.Faces) - len(s.Faces) + 1, len(s.Edges))
        if fold == 0:
            check(f"{n} flat", s.BoundBox.ZLength < 1e-6)
    doc.removeObject(a.Name)
    doc.removeObject(b.Name)

if 0 in numbers:
    for key, want in ((70, 70), ("J26", 70), ("cube", 1), ("70", 70), ("gyrobifastigium", 70), ("echidna", 141)):
        check(f"find {key}", N.find(key) == want)
    for n, (label, _) in N.index().items():
        check(f"label {n}", label == f"{n} {N.load(n).name}", label)
        check(f"find {label}", N.find(N.load(n).name) == n)
    for key in ("pentagonal", "nonsense", "", 999):
        try:
            N.find(key)
            check(f"find {key!r} rejected", False)
        except ValueError:
            pass
    solid, net = N.create(doc, 1, 10, True, True)
    check("solid and net apart", not solid.Shape.BoundBox.intersect(net.Shape.BoundBox))
    where = net.Placement.Base
    net.Fold, net.Polyhedron, net.EdgeLength = 1, N.index()[3][0], 20
    doc.recompute()
    check("change polyhedron", len(net.Shape.Faces) == 12 and net.Shape.Volume > 60000 and net.Placement.Base == where)
    net.EdgeLength = 0
    doc.recompute()
    check("zero edge refused", not net.isValid())
    net.EdgeLength = 20
    path = os.path.join(tempfile.mkdtemp(), "t.FCStd")
    doc.recompute()
    doc.saveAs(path)
    App.closeDocument(doc.Name)
    doc = App.openDocument(path)
    net = doc.getObject("Net")
    net.Fold = 0.25
    doc.recompute()
    check("works after reopening", net.isValid() and net.Check == "Net, 25 % folded", net.Check)
print(f"{len(numbers)} polyhedra, {len(failures)} failures", flush=True)
if failures:
    raise RuntimeError(f"{len(failures)} failures")
