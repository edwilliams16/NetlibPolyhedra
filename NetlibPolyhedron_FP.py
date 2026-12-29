# SPDX-License-Identifier: LGPL-2.1-or-later
"""Parametric polyhedra and folding nets from the netlib polyhedra database.

Run the macro, pick a polyhedron by number, name or Johnson number, and choose
whether to make the solid, its folding net, or both. Double-click a net to get
a slider that folds it from flat to closed. The solid is made directly from its
faces; the net makes the same solid independently, by turning each face about
its hinge.

From Python:

    import NetlibPolyhedron_FP as N
    N.make_polyhedron(doc, 70, build="Faces", edge_length=10)
    N.make_polyhedron(doc, "J26", build="Net", fold=0.5)

FreeCAD must be able to import this file under its own name, because saved
documents import the proxy classes from it: install it with the Addon Manager,
or put it in the macro directory. The data files are expected
in the folder poly_fixed beside this file (beside the real file if this is a
symbolic link).

The data come from https://netlib.org/polyhedra, by Andrew Hume of AT&T Bell
Laboratories, with corrections by George W. Hart and others: see README.md.
"""

__Name__ = "NetlibPolyhedron_FP"
__Comment__ = "Parametric polyhedra and folding nets from the netlib polyhedra database."
__Author__ = "Ed Williams"
__Version__ = "1.1.1"
__Date__ = "2026-12-28"
__License__ = "LGPL-2.1-or-later"
__Requires__ = "FreeCAD >= 1.1"
__Help__ = "Run the macro and pick a polyhedron. Double-click a net to fold it."

import re
from collections import defaultdict
from functools import lru_cache
from math import atan2, cos, pi, sin
from pathlib import Path as pyPath

import FreeCAD as App
import numpy as np
import Part

TITLE = "Netlib Polyhedron"
DATA = pyPath(__file__).resolve().parent / "poly_fixed"
FACES, NET = "Faces", "Net"
MERGE = 1e-6  # of the longest edge: corners closer than this are one vertex
OVERLAPPING = (139, 140, 141)  # nets that overlap themselves when flat


# ---------------------------------------------------------------- data

class Polyhedron:
    """One data file, scaled to a longest edge of 1."""

    def __init__(self, path):
        sections, lines = {}, []
        for line in path.read_text().splitlines():
            if line.startswith(":"):
                lines = sections[line[1:].strip()] = []
            elif line.strip():
                lines.append(line)
        self.name, self.number = sections["name"][0].strip(), int(sections["number"][0])
        # "value[exact expression]": only the value is used
        self.points = np.array([
            [float(x) for x in re.sub(r"\[.*?\]", " ", line).split()] for line in sections["vertices"][1:]
        ])
        self.net, self.solid = (
            [[int(x) for x in line.split()[1:]] for line in sections[key][1:]] for key in ("net", "solid")
        )
        longest = max(np.linalg.norm(p - np.roll(p, 1, axis=0), axis=1).max()
                      for p in (self.points[f] for f in self.solid))
        self.points /= longest
        hinges = defaultdict(list)
        for line in sections["hinges"][1:]:
            f1, s1, f2, s2, angle = line.split()
            f1, s1, f2, s2 = int(f1), int(s1), int(f2), int(s2)
            # turn from flat, positive away from the viewer, in (-pi, pi)
            turn = (pi - float(angle) + pi) % (2 * pi) - pi
            hinges[f1].append((f2, s1, s2, turn))
            hinges[f2].append((f1, s2, s1, turn))
        self.order = self.fold_order(hinges)

    def fold_order(self, hinges):
        """(face, parent, side of the face, side of the parent, turn), parents
        first, starting at the face from which the other faces are nearest."""
        def walk(root):
            order, depth = [(root, None, None, None, 0.0)], {root: 0}
            for face, *_ in order:
                for other, side, other_side, turn in hinges[face]:
                    if other not in depth:
                        depth[other] = depth[face] + 1
                        order.append((other, face, other_side, side, turn))
            return max(depth.values()), order
        _, order = min((walk(root) for root in range(len(self.net))), key=lambda x: x[0])
        if len(order) != len(self.net):
            raise ValueError(f"{self.name}: the hinges do not connect the net")
        return order

    def assembled(self):
        """The corners of each face of the solid."""
        centre = np.mean(self.points[sorted({i for f in self.solid for i in f})], axis=0)
        return [self.points[f] - centre for f in self.solid]

    def folded(self, fold):
        """The corners of each face of the net, folded by fold (0 flat, 1 closed).
        The first face in fold order stays in the xy-plane, centred on the origin."""
        flat = [self.points[f] for f in self.net]
        centre = flat[self.order[0][0]].mean(axis=0)
        place, corners = {}, [None] * len(flat)
        for face, parent, _, side, turn in self.order:
            if parent is None:
                rotation, move = np.eye(3), -centre
            else:
                rotation, move = place[parent]
                a, b = flat[parent][side], flat[parent][(side + 1) % len(flat[parent])]
                local = axis_rotation(b - a, fold * turn)
                move = rotation @ (a - local @ a) + move
                rotation = rotation @ local
            place[face] = rotation, move
            corners[face] = flat[face] @ rotation.T + move
        return corners


def axis_rotation(axis, angle):
    x, y, z = axis / np.linalg.norm(axis)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + sin(angle) * k + (1 - cos(angle)) * k @ k


@lru_cache(maxsize=1)
def index():
    """{number: (label, path)} of the data files"""
    found = {}
    for path in DATA.glob("poly*.txt"):
        if re.fullmatch(r"poly\d+", path.stem):
            lines = path.read_text().splitlines()
            name = lines[lines.index(":name") + 1].strip()  # not always the first section
            number = int(path.stem[4:])
            found[number] = f"{number} {name}", path
    if not found:
        raise FileNotFoundError(f"No polyhedron data files in {DATA}")
    return dict(sorted(found.items()))


@lru_cache(maxsize=8)
def load(number):
    return Polyhedron(index()[number][1])


def find(key):
    """Number of the polyhedron given by number, name or Johnson number ("J26")."""
    text = str(key).strip().lower()
    names = {number: label.split(" ", 1)[1].lower() for number, (label, _) in index().items()}
    if text.isdigit() and int(text) in names:
        return int(text)
    exact = [n for n, name in names.items()
             if text in (name, name.split(" (")[0]) or name.endswith(f"({text})")]
    partial = [n for n, name in names.items() if text and text in name]
    for matches in (exact, partial):
        if len(matches) == 1:
            return matches[0]
    if not partial:
        raise ValueError(f"No polyhedron matches '{key}'")
    raise ValueError(f"'{key}' matches {len(partial)} polyhedra: " + ", ".join(names[n] for n in partial[:6]))


# ---------------------------------------------------------------- shapes

def normal(corners):
    return np.cross(corners, np.roll(corners, -1, axis=0)).sum(axis=0)


def merged(corners):
    """Unite corners that coincide: (points, faces as lists of indices)"""
    points, faces = [], []
    for face in corners:
        faces.append([])
        for p in face:
            if points:
                distance = np.linalg.norm(np.array(points) - p, axis=1)
                k = int(distance.argmin())
                if distance[k] < MERGE:
                    faces[-1].append(k)
                    continue
            faces[-1].append(len(points))
            points.append(p)
    return np.array(points), faces


def bodies(points, faces):
    """Group the faces into bodies. More than one means that bodies touch
    along edges, as in 137 and 138, where four faces meet: there, faces with
    material between them belong together. Faces must be oriented outward."""
    uses = defaultdict(list)
    for k, face in enumerate(faces):
        for a, b in zip(face, face[1:] + face[:1]):
            uses[min(a, b), max(a, b)].append((k, a, b))
    if any(len(use) % 2 for use in uses.values()):
        raise ValueError("the faces do not close")
    group = list(range(len(faces)))

    def root(k):
        while group[k] != k:
            k = group[k]
        return k

    for (a0, b0), use in uses.items():
        if len(use) == 2:
            group[root(use[0][0])] = root(use[1][0])
            continue
        t = points[b0] - points[a0]
        t /= np.linalg.norm(t)
        e1 = np.cross(t, [1, 0, 0] if abs(t[0]) < 0.7 else [0, 1, 0])
        e2 = np.cross(t, e1)
        around = []
        for k, a, _ in use:
            n = normal(points[faces[k]])
            inward = np.cross(n, t if a == a0 else -t)  # in the face, away from the edge
            around.append((atan2(inward @ e2, inward @ e1), -1 if a == a0 else 1, k))
        for angle, sense, k in around:  # sense: turning into the material
            _, other = min(((x - angle) * sense % (2 * pi), j) for x, _, j in around if j != k)
            group[root(k)] = root(other)
    result = defaultdict(list)
    for k in range(len(faces)):
        result[root(k)].append(faces[k])
    return list(result.values())


def closed_shape(corners, size):
    """A solid, or a compound of solids that touch along edges"""
    points, faces = merged(corners)
    vectors = [App.Vector(*p) for p in points * size]
    solids = []
    for body in bodies(points, faces):
        shell = Part.Shell([Part.Face(Part.makePolygon([vectors[k] for k in f + f[:1]])) for f in body])
        if not shell.isClosed():
            raise ValueError("the faces do not close")
        solids.append(Part.Solid(shell))
    return solids[0] if len(solids) == 1 else Part.makeCompound(solids)


def open_shape(poly, corners, size):
    """The faces of a partly folded net, sharing their hinge edges"""
    vertices, edges, faces = {}, {}, [None] * len(corners)
    for face, parent, side, parent_side, _ in poly.order:
        n = len(corners[face])
        if parent is not None:
            m = len(corners[parent])
            edges[face, side] = edges[parent, parent_side]
            vertices[face, side] = vertices[parent, (parent_side + 1) % m]
            vertices[face, (side + 1) % n] = vertices[parent, parent_side]
        for k in range(n):
            if (face, k) not in vertices:
                vertices[face, k] = Part.Vertex(App.Vector(*(corners[face][k] * size)))
        for k in range(n):
            if (face, k) not in edges:
                edges[face, k] = Part.Edge(vertices[face, k], vertices[face, (k + 1) % n])
        made = Part.Face(Part.Wire([edges[face, k] for k in range(n)]))
        if made.normalAt(0, 0).dot(App.Vector(*normal(corners[face]))) < 0:
            made.reverse()
        faces[face] = made
    return Part.makeCompound(faces)


def verdict(shape):
    """(ok, description) of a shape that should be closed"""
    solids = shape.Solids
    problems = []
    for solid in solids:
        try:
            solid.check(True)  # raises ValueError if self-intersecting, etc.
        except ValueError as error:
            problems.append(str(error).strip().splitlines()[0])
    if not shape.isValid():
        problems.append("invalid shape")
    if any(solid.Volume <= 0 for solid in solids):
        problems.append("inside out")
    if problems:
        return False, "NOT VALID: " + "; ".join(dict.fromkeys(problems))
    if len(solids) == 1:
        return True, "Valid solid"
    return True, f"Valid: {len(solids)} solids touching along edges"


# ---------------------------------------------------------------- document objects

class NetlibPolyhedron_FP:
    def __init__(self, fp):
        # When run as a macro the class lives in __main__, which cannot be
        # imported when a saved document is reopened: use the file name.
        self.__module__ = pyPath(__file__).stem
        self.add_properties(fp)
        fp.Proxy = self

    @staticmethod
    def add_properties(fp):
        have = set(fp.PropertiesList)

        def add(kind, name, group, doc, mode=0):
            if name in have:
                return False
            fp.addProperty(kind, name, group, doc, mode)
            return True

        if add("App::PropertyEnumeration", "Polyhedron", "Polyhedron", "Number and name in the netlib database"):
            fp.Polyhedron = [label for label, _ in index().values()]
        if add("App::PropertyLength", "EdgeLength", "Polyhedron", "Length of the longest edge"):
            fp.EdgeLength = 10
        if add("App::PropertyEnumeration", "Build", "Polyhedron",
               "Faces: solid made directly from its faces. Net: net that folds up into the solid"):
            fp.Build = [FACES, NET]
        if add("App::PropertyFloatConstraint", "Fold", "Polyhedron",
               "With Build = Net: from 0, flat, to 1, closed into a solid"):
            fp.Fold = (0.0, 0.0, 1.0, 0.05)
        add("App::PropertyString", "Check", "Result", "What was made, and whether it is valid", 1 | 8)
        fp.setEditorMode("Fold", 0 if fp.Build == NET else 2)

    def onDocumentRestored(self, fp):
        self.add_properties(fp)

    def onChanged(self, fp, prop):
        if prop == "Build" and "Fold" in fp.PropertiesList:
            fp.setEditorMode("Fold", 0 if fp.Build == NET else 2)

    def execute(self, fp):
        size = fp.EdgeLength.Value
        if size <= 0:
            raise ValueError("EdgeLength must be greater than zero")
        poly = load(int(fp.Polyhedron.split()[0]))
        placement, ok = fp.Placement, True
        if fp.Build == NET and fp.Fold < 1:
            shape = open_shape(poly, poly.folded(fp.Fold), size)
            check = "Flat net" if fp.Fold == 0 else f"Net, {100 * fp.Fold:.4g} % folded"
            if fp.Fold == 0 and poly.number in OVERLAPPING:
                check += " (overlaps itself)"
        else:
            shape = closed_shape(poly.folded(1.0) if fp.Build == NET else poly.assembled(), size)
            ok, check = verdict(shape)
        fp.Shape = shape
        fp.Placement = placement
        fp.Check = check
        if not ok:
            App.Console.PrintWarning(f"{fp.Label}: {check}\n")

    def dumps(self):
        return None

    def loads(self, state):
        return None


class ViewProviderNetlibPolyhedron:
    """Only adds the fold slider, on double-click"""

    def __init__(self, vobj):
        self.__module__ = pyPath(__file__).stem  # see NetlibPolyhedron_FP
        vobj.Proxy = self

    def doubleClicked(self, vobj):
        if vobj.Object.Build != NET:
            return False
        return vobj.Document.setEdit(vobj.Object.Name)

    def setEdit(self, vobj, mode=0):
        import FreeCADGui as Gui

        if mode != 0 or vobj.Object.Build != NET or Gui.Control.activeDialog():
            return None  # default behaviour
        Gui.Control.showDialog(FoldPanel(vobj.Object))
        return True

    def unsetEdit(self, vobj, mode=0):
        import FreeCADGui as Gui

        if mode != 0:
            return None
        Gui.Control.closeDialog()
        return True

    def dumps(self):
        return None

    def loads(self, state):
        return None


class FoldPanel:
    """Task panel with the fold slider. OK keeps the fold, Cancel restores it."""

    STEPS = 200

    def __init__(self, fp):
        from PySide import QtCore, QtWidgets  # type: ignore[import-not-found]

        self.fp, self.doc, self.before = fp, fp.Document, fp.Fold
        self.busy = False
        self.form = QtWidgets.QWidget()
        self.form.setWindowTitle(f"Fold {fp.Label}")
        self.slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.slider.setRange(0, self.STEPS)
        self.slider.setTickPosition(QtWidgets.QSlider.TicksBelow)
        self.slider.setTickInterval(self.STEPS // 4)
        self.slider.setValue(round(fp.Fold * self.STEPS))
        self.label = QtWidgets.QLabel(fp.Check)
        self.label.setWordWrap(True)
        row = QtWidgets.QHBoxLayout()
        for widget in (QtWidgets.QLabel("Flat"), self.slider, QtWidgets.QLabel("Closed")):
            row.addWidget(widget)
        layout = QtWidgets.QVBoxLayout(self.form)
        layout.addLayout(row)
        layout.addWidget(self.label)
        # One update for all the slider moves that arrive while the last is drawn
        self.timer = QtCore.QTimer(self.form)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.update)
        self.slider.valueChanged.connect(lambda _: self.timer.start(0))
        self.doc.openTransaction("Fold net")

    def update(self):
        if self.busy:  # a recompute may process events
            self.timer.start(20)
            return
        self.busy = True
        try:
            self.fp.Fold = self.slider.value() / self.STEPS
            self.fp.recompute()
            self.label.setText(self.fp.Check)
        finally:
            self.busy = False

    def finish(self, keep):
        import FreeCADGui as Gui

        pending = self.timer.isActive()
        self.timer.stop()
        if keep:
            if pending:
                self.update()
            self.doc.commitTransaction()
        else:
            self.doc.abortTransaction()
            if self.fp.Fold != self.before:
                self.fp.Fold = self.before
        self.doc.recompute()
        Gui.getDocument(self.doc.Name).resetEdit()
        return True

    def accept(self):
        return self.finish(True)

    def reject(self):
        return self.finish(False)


def make_polyhedron(doc, key, build=FACES, edge_length=10.0, fold=0.0):
    """Add a polyhedron to doc. key is its number, name or Johnson number;
    build is "Faces" or "Net"; fold, for a net, is from 0 (flat) to 1 (closed)."""
    number = find(key)
    label = index()[number][0]
    fp = doc.addObject("Part::FeaturePython", "Net" if build == NET else "Polyhedron")
    NetlibPolyhedron_FP(fp)
    fp.Polyhedron = label
    fp.EdgeLength = edge_length
    fp.Build = build
    fp.Fold = fold
    fp.Label = label.split(" ", 1)[1] + (" net" if build == NET else "")
    if fp.ViewObject:
        ViewProviderNetlibPolyhedron(fp.ViewObject)
    fp.recompute()
    return fp


# ---------------------------------------------------------------- dialog

def ask():
    """(number, edge length, make solid, make net), or None if cancelled"""
    import FreeCADGui as Gui
    from PySide import QtCore, QtWidgets  # type: ignore[import-not-found]

    dialog = QtWidgets.QDialog(Gui.getMainWindow())
    dialog.setObjectName("NetlibPolyhedronDialog")
    dialog.setWindowTitle(TITLE)
    search = QtWidgets.QLineEdit()
    search.setPlaceholderText("Search by number, name or Johnson number (J26)")
    search.setClearButtonEnabled(True)
    names = QtWidgets.QListWidget()
    for number, (label, _) in index().items():
        item = QtWidgets.QListWidgetItem(label)
        item.setData(QtCore.Qt.UserRole, number)
        names.addItem(item)
    names.setCurrentRow(0)
    size = Gui.UiLoader().createWidget("Gui::QuantitySpinBox")
    size.setProperty("unit", "mm")
    size.setProperty("minimum", 0.001)
    size.setProperty("rawValue", 10.0)
    solid, net = QtWidgets.QCheckBox("Solid"), QtWidgets.QCheckBox("Folding net (double-click it to fold)")
    solid.setChecked(True)
    net.setChecked(True)
    buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)

    def refresh():
        item = names.currentItem()
        chosen = item is not None and not item.isHidden()
        buttons.button(QtWidgets.QDialogButtonBox.Ok).setEnabled(
            chosen and (solid.isChecked() or net.isChecked()))

    def narrow(text):
        text = text.strip().lower()
        rows = range(names.count())
        for row in rows:
            label = names.item(row).text().lower()
            if text.isdigit():
                shown = label.startswith(text)
            elif re.fullmatch(r"j\d+", text):
                shown = f"({text}" in label
            else:
                shown = all(word in label for word in text.split())
            names.item(row).setHidden(not shown)
        shown = [row for row in rows if not names.item(row).isHidden()]
        if shown and names.currentRow() not in shown or text and shown:
            names.setCurrentRow(shown[0])
        refresh()

    search.textChanged.connect(narrow)
    names.currentItemChanged.connect(lambda *_: refresh())
    names.itemDoubleClicked.connect(lambda _: buttons.button(QtWidgets.QDialogButtonBox.Ok).click())
    solid.toggled.connect(lambda _: refresh())
    net.toggled.connect(lambda _: refresh())
    layout = QtWidgets.QVBoxLayout(dialog)
    layout.addWidget(search)
    layout.addWidget(names)
    form = QtWidgets.QFormLayout()
    form.addRow("Longest edge:", size)
    form.addRow("Make:", solid)
    form.addRow("", net)
    layout.addLayout(form)
    layout.addWidget(buttons)
    dialog.resize(420, 520)
    if dialog.exec() != QtWidgets.QDialog.Accepted:
        return None
    return (names.currentItem().data(QtCore.Qt.UserRole), size.property("rawValue"),
            solid.isChecked(), net.isChecked())


def create(doc, number, edge_length, solid, net):
    """Make the solid and/or the flat net beside it, as one undo step"""
    doc.openTransaction(TITLE)
    try:
        made = []
        if solid:
            made.append(make_polyhedron(doc, number, FACES, edge_length))
        if net:
            made.append(make_polyhedron(doc, number, NET, edge_length))
        if solid and net:
            gap = made[0].Shape.BoundBox.XMax - made[1].Shape.BoundBox.XMin + edge_length
            made[1].Placement.Base = App.Vector(gap, 0, 0)
        doc.recompute()
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction()
        raise
    return made


def main():
    import FreeCADGui as Gui
    from PySide import QtWidgets  # type: ignore[import-not-found]

    try:
        index()
    except FileNotFoundError as error:
        QtWidgets.QMessageBox.warning(Gui.getMainWindow(), TITLE, str(error))
        return
    choice = ask()
    if choice is None:
        return
    made = create(App.ActiveDocument or App.newDocument(), *choice)
    bad = [f"{fp.Label}: {fp.Check or 'could not be made, see the Report view'}"
           for fp in made if not fp.isValid() or fp.Check.startswith("NOT")]
    if bad:
        QtWidgets.QMessageBox.warning(Gui.getMainWindow(), TITLE, "\n".join(bad))
    Gui.ActiveDocument.ActiveView.fitAll()


if __name__ == "__main__":
    main()
