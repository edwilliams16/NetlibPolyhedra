# polyhedra

`NetlibPolyhedron.FCMacro` is a FreeCAD macro that makes parametric
(FeaturePython) solids and folding nets of the 142 polyhedra in the
[netlib polyhedra database](https://netlib.org/polyhedra/). It uses a corrected
copy of the database. It replaces a macro
[published on the FreeCAD forum](https://forum.freecad.org/t/new-polyhedron-macro-based-on-netlib-library/66237).

![Net of the truncated icosahedron, flat, partly folded and closed](images/folding.png)

*The net of the truncated icosahedron (18) with Fold = 0, 0.4, 0.75 and 1.*

## Install

With the Addon Manager: in its preferences, add the custom repository
`https://github.com/edwilliams16/NetlibPolyhedra` with branch `main`. Then
install NetlibPolyhedra from the list and restart FreeCAD. The macro is
`NetlibPolyhedron.FCMacro`.

By hand: put the whole folder in the `Mod` folder of your FreeCAD user data
directory, under the name `NetlibPolyhedra`, and copy or link
`NetlibPolyhedron.FCMacro` into the macro directory. For FreeCAD 26.3 on Linux:

```
git clone https://github.com/edwilliams16/NetlibPolyhedra ~/.local/share/FreeCAD/v26-3/Mod/NetlibPolyhedra
ln -s ../Mod/NetlibPolyhedra/NetlibPolyhedron.FCMacro ~/.local/share/FreeCAD/v26-3/Macro/
```

If you put an earlier version of `NetlibPolyhedron_FP.py` in the macro
directory, remove it, so that it is not used instead of this one. Documents made
with earlier versions still work, and are updated when you save them.

### Toolbar button

The Addon Manager does not make a toolbar button for this macro. To add one
with the <img src="images/soccer_ball.svg" width="20" height="20" alt="soccer ball"> icon:

1. Open Tools → Customize → Macros. Choose `NetlibPolyhedron.FCMacro` as the
   macro, and enter a menu text such as `Netlib Polyhedron`.
2. Click the `…` button beside Icon, then Icon Folders, and add the folder
   `Mod/NetlibPolyhedra/images` in your FreeCAD user data directory. For
   FreeCAD 26.3 on Linux that is
   `~/.local/share/FreeCAD/v26-3/Mod/NetlibPolyhedra/images`. If the file
   dialog hides `.local`, type the path. The new icon is added at the end of
   the icons shown: scroll down to the last one and pick `soccer_ball`.
3. Click Add.
4. On the Toolbars tab, choose the category Macros on the left. On the right,
   choose Global to have the button in every workbench, and click New to make a
   toolbar. Select the macro and move it to the toolbar with the right arrow.

If the button does not appear at once, switch workbench or restart FreeCAD.

## Use

1. Run the macro. Search by number, name or Johnson number (`J26`), set the
   longest edge, and choose the solid, the folding net, or both.
2. Double-click a net to fold it with a slider. OK keeps the fold, as one undo
   step; Cancel restores it.

The solid is made directly from its faces. The net makes the same solid
independently, by turning each face about its hinge. Nets are drawn as seen
from outside, so they fold downwards.

## Properties

| Property | Meaning |
|---|---|
| Polyhedron | Number and name in the database |
| EdgeLength | Length of the longest edge |
| Build | `Faces`: solid made from its faces. `Net`: net that folds up into the solid |
| Fold | For a net: from 0, flat, to 1, closed into a solid |
| Check | Read-only: what was made, and whether it is valid |

## From Python

```python
import FreeCAD as App
import freecad.netlib_polyhedra.polyhedron as N

doc = App.newDocument()
N.make_polyhedron(doc, 70, build="Faces", edge_length=10)
N.make_polyhedron(doc, "J26", build="Net", fold=0.5)
```

## Files

| File | Contents |
|---|---|
| `NetlibPolyhedron.FCMacro` | The macro to run |
| `freecad/netlib_polyhedra/polyhedron.py` | Its code |
| `freecad/netlib_polyhedra/poly_fixed/` | Corrected data, called `poly_fixed/` below |
| `NetlibPolyhedron_FP.py` | Lets documents made with versions before 1.2.0 work |
| `package.xml` | Description for the Addon Manager |
| `SECURITY.md` | How to report a security problem |
| `LICENSE` | Licence of the code |
| `LICENSE-Data` | Licence of the corrections to the data |

The `main` branch holds only what the macro needs. The [`dev` branch](https://github.com/edwilliams16/NetlibPolyhedra/tree/dev)
has the same files and also:

| File | Contents |
|---|---|
| `fix_polyhedra.py` | Makes `poly_fixed/` from `poly_all/`: `python3 fix_polyhedra.py poly_all freecad/netlib_polyhedra/poly_fixed` |
| `check_polyhedra.py` | Checks data files without FreeCAD: `python3 check_polyhedra.py freecad/netlib_polyhedra/poly_fixed` |
| `tests/` | `freecadcmd tests/test_netlib_polyhedron.py` builds every polyhedron both ways and compares them |
| `.github/` | Runs these checks on GitHub after each change |
| `poly_all/` | Input data: the [netlib files](https://netlib.org/polyhedra/) with earlier corrections to 22 of them merged in |

The two scripts need numpy. The file format is described in
[poly.man](https://netlib.org/polyhedra/poly.man).

## What was corrected

42 of the 142 files in `poly_fixed/` differ from the input data in
[`poly_all/`](https://github.com/edwilliams16/NetlibPolyhedra/tree/dev/poly_all), on the `dev` branch. Each of them says
what was changed in its `:comment` section.

| Files | Problem | Correction |
|---|---|---|
| 5, 6, 8 | The faces pass through each other, so they do not bound a valid solid | Visible facets instead, with a new net |
| 7 | As above, and the net was a copy of that of 5 and did not close | Rebuilt, with a new net |
| 66–69 | Triangles missing from the net | Added |
| 70, 81 | No net | New net |
| 108, 115 | The net folded into the wrong shape | Pieces re-attached |
| 116–119, 128–136 | Coordinates and hinge angles not accurate enough | Recalculated |
| 29, 33–44, 65, 76, 137, 138 | Errors in face counts, dihedral tables, names or exact expressions | Corrected |

Where needed, the coordinates and dihedral tables of the files in the first
rows were recalculated too. In 5–8, `:sfaces` and `:svertices` still describe the
polyhedron with its intersecting faces, not the facets.

Files 70, 81, 108 and 115, among others, include corrections to the solid made
by George W. Hart in 1996.

## Limitations

- 137 and 138 consist of 4 and 8 tetrahedra that touch only along edges. That
  cannot be one valid solid, so the macro makes a compound of solids.
- The nets of 139, 140 and 141 fold correctly but overlap themselves when flat.
  For 139 and 141 an exhaustive search showed that no net in one piece avoids
  this without cutting facets. For 140 none was found.
- Tested on Linux with FreeCAD 1.1.1, 1.1.4 and 26.3, and run by hand on macOS
  with FreeCAD 1.1.4.

## Credits and licence

The polyhedra come from the [netlib polyhedra database](https://netlib.org/polyhedra/),
the work of Andrew Hume of AT&T Bell Laboratories; see also his report *Exact
Descriptions of Regular and Semi-Regular Polyhedra and Their Duals*, Computing
Science Technical Report 130, 1986. George W. Hart corrected several of the
files in 1996. Thanks to them and to netlib for making the data available.

The code is licensed under the GNU Lesser General Public License, version 2.1
or later: see [LICENSE](LICENSE). That licence does not cover the netlib data in
`poly_all/` and `poly_fixed/`. The data files state no
copyright or licence, and appear to be treated as public domain. The
[netlib FAQ](https://netlib.org/misc/faq.html) says that "most netlib software
packages have no restrictions on their use but we recommend you check with the
authors to be sure".

The corrections made by this project to the files in `poly_fixed/` are licensed
under the Creative Commons Attribution 4.0 International licence (CC-BY-4.0):
see [LICENSE-Data](LICENSE-Data). It covers only those corrections, not the
original netlib data or the corrections by George W. Hart. Please credit the
netlib sources named above too.

## The polyhedra

Vertices and faces are those of the solid in the data file. Names are those of
the database, linked to Wikipedia; where Wikipedia uses another name, or has
only a general article, its title is given.

### Regular polyhedra

5–8 are given by their visible facets; see [What was corrected](#what-was-corrected).

| No. | Polyhedron | Vertices | Faces | Kinds of face | Corrected |
|---|---|---|---|---|---|
| 0 | [tetrahedron](https://en.wikipedia.org/wiki/Tetrahedron) | 4 | 4 | 4 × triangle |  |
| 1 | [cube](https://en.wikipedia.org/wiki/Cube) | 8 | 6 | 6 × quadrilateral |  |
| 2 | [octahedron](https://en.wikipedia.org/wiki/Octahedron) | 6 | 8 | 8 × triangle |  |
| 3 | [dodecahedron](https://en.wikipedia.org/wiki/Dodecahedron) | 20 | 12 | 12 × pentagon |  |
| 4 | [icosahedron](https://en.wikipedia.org/wiki/Icosahedron) | 12 | 20 | 20 × triangle |  |
| 5 | [small stellated dodecahedron](https://en.wikipedia.org/wiki/Small_stellated_dodecahedron) | 32 | 60 | 60 × triangle | yes |
| 6 | [great dodecahedron](https://en.wikipedia.org/wiki/Great_dodecahedron) | 32 | 60 | 60 × triangle | yes |
| 7 | [great stellated dodecahedron](https://en.wikipedia.org/wiki/Great_stellated_dodecahedron) | 32 | 60 | 60 × triangle | yes |
| 8 | [great icosahedron](https://en.wikipedia.org/wiki/Great_icosahedron) | 92 | 180 | 180 × triangle | yes |

### Archimedean solids

| No. | Polyhedron | Vertices | Faces | Kinds of face | Corrected |
|---|---|---|---|---|---|
| 9 | [truncated tetrahedron](https://en.wikipedia.org/wiki/Truncated_tetrahedron) | 12 | 8 | 4 × triangle, 4 × hexagon |  |
| 10 | [cuboctahedron](https://en.wikipedia.org/wiki/Cuboctahedron) | 12 | 14 | 8 × triangle, 6 × quadrilateral |  |
| 11 | [truncated cube](https://en.wikipedia.org/wiki/Truncated_cube) | 24 | 14 | 8 × triangle, 6 × octagon |  |
| 12 | [truncated octahedron](https://en.wikipedia.org/wiki/Truncated_octahedron) | 24 | 14 | 6 × quadrilateral, 8 × hexagon |  |
| 13 | [rhombicuboctahedron](https://en.wikipedia.org/wiki/Rhombicuboctahedron) | 24 | 26 | 8 × triangle, 18 × quadrilateral |  |
| 14 | [great rhombicuboctahedron](https://en.wikipedia.org/wiki/Truncated_cuboctahedron) (Wikipedia: Truncated cuboctahedron) | 48 | 26 | 12 × quadrilateral, 8 × hexagon, 6 × octagon |  |
| 15 | [snub cube (laevo)](https://en.wikipedia.org/wiki/Snub_cube) | 24 | 38 | 32 × triangle, 6 × quadrilateral |  |
| 16 | [icosidodecahedron](https://en.wikipedia.org/wiki/Icosidodecahedron) | 30 | 32 | 20 × triangle, 12 × pentagon |  |
| 17 | [truncated dodecahedron](https://en.wikipedia.org/wiki/Truncated_dodecahedron) | 60 | 32 | 20 × triangle, 12 × decagon |  |
| 18 | [truncated icosahedron](https://en.wikipedia.org/wiki/Truncated_icosahedron) | 60 | 32 | 12 × pentagon, 20 × hexagon |  |
| 19 | [rhombicosidodecahedron](https://en.wikipedia.org/wiki/Rhombicosidodecahedron) | 60 | 62 | 20 × triangle, 30 × quadrilateral, 12 × pentagon |  |
| 20 | [great rhombicosidodecahedron](https://en.wikipedia.org/wiki/Truncated_icosidodecahedron) (Wikipedia: Truncated icosidodecahedron) | 120 | 62 | 30 × quadrilateral, 20 × hexagon, 12 × decagon |  |
| 21 | [snub dodecahedron (laevo)](https://en.wikipedia.org/wiki/Snub_dodecahedron) | 60 | 92 | 80 × triangle, 12 × pentagon |  |

### Prisms and antiprisms

| No. | Polyhedron | Vertices | Faces | Kinds of face | Corrected |
|---|---|---|---|---|---|
| 22 | [triangular prism](https://en.wikipedia.org/wiki/Triangular_prism) | 6 | 5 | 2 × triangle, 3 × quadrilateral |  |
| 23 | [pentagonal prism](https://en.wikipedia.org/wiki/Pentagonal_prism) | 10 | 7 | 5 × quadrilateral, 2 × pentagon |  |
| 24 | [hexagonal prism](https://en.wikipedia.org/wiki/Hexagonal_prism) | 12 | 8 | 6 × quadrilateral, 2 × hexagon |  |
| 25 | [octagonal prism](https://en.wikipedia.org/wiki/Octagonal_prism) | 16 | 10 | 8 × quadrilateral, 2 × octagon |  |
| 26 | [decagonal prism](https://en.wikipedia.org/wiki/Prism_%28geometry%29) (Wikipedia: Prism (geometry)) | 20 | 12 | 10 × quadrilateral, 2 × decagon |  |
| 27 | [square antiprism](https://en.wikipedia.org/wiki/Square_antiprism) | 8 | 10 | 8 × triangle, 2 × quadrilateral |  |
| 28 | [pentagonal antiprism](https://en.wikipedia.org/wiki/Pentagonal_antiprism) | 10 | 12 | 10 × triangle, 2 × pentagon |  |
| 29 | [hexagonal antiprism](https://en.wikipedia.org/wiki/Hexagonal_antiprism) | 12 | 14 | 12 × triangle, 2 × hexagon | yes |
| 30 | [octagonal antiprism](https://en.wikipedia.org/wiki/Antiprism) (Wikipedia: Antiprism) | 16 | 18 | 16 × triangle, 2 × octagon |  |
| 31 | [decagonal antiprism](https://en.wikipedia.org/wiki/Antiprism) (Wikipedia: Antiprism) | 20 | 22 | 20 × triangle, 2 × decagon |  |

### Catalan solids (duals of the Archimedean solids)

| No. | Polyhedron | Vertices | Faces | Kinds of face | Corrected |
|---|---|---|---|---|---|
| 32 | [triakis tetrahedron](https://en.wikipedia.org/wiki/Triakis_tetrahedron) | 8 | 12 | 12 × triangle |  |
| 33 | [rhombic dodecahedron](https://en.wikipedia.org/wiki/Rhombic_dodecahedron) | 14 | 12 | 12 × quadrilateral | yes |
| 34 | [triakis octahedron](https://en.wikipedia.org/wiki/Triakis_octahedron) | 14 | 24 | 24 × triangle | yes |
| 35 | [tetrakis hexahedron](https://en.wikipedia.org/wiki/Tetrakis_hexahedron) | 14 | 24 | 24 × triangle | yes |
| 36 | [trapezoidal icositetrahedron](https://en.wikipedia.org/wiki/Deltoidal_icositetrahedron) (Wikipedia: Deltoidal icositetrahedron) | 26 | 24 | 24 × quadrilateral | yes |
| 37 | [hexakis octahedron](https://en.wikipedia.org/wiki/Disdyakis_dodecahedron) (Wikipedia: Disdyakis dodecahedron) | 26 | 48 | 48 × triangle | yes |
| 38 | [pentagonal icositetrahedron (dextro)](https://en.wikipedia.org/wiki/Pentagonal_icositetrahedron) | 38 | 24 | 24 × pentagon | yes |
| 39 | [rhombic triacontahedron](https://en.wikipedia.org/wiki/Rhombic_triacontahedron) | 32 | 30 | 30 × quadrilateral | yes |
| 40 | [triakis icosahedron](https://en.wikipedia.org/wiki/Triakis_icosahedron) | 32 | 60 | 60 × triangle | yes |
| 41 | [pentakis dodecahedron](https://en.wikipedia.org/wiki/Pentakis_dodecahedron) | 32 | 60 | 60 × triangle | yes |
| 42 | [trapezoidal hexecontahedron](https://en.wikipedia.org/wiki/Deltoidal_hexecontahedron) (Wikipedia: Deltoidal hexecontahedron) | 62 | 60 | 60 × quadrilateral | yes |
| 43 | [hexakis icosahedron](https://en.wikipedia.org/wiki/Disdyakis_triacontahedron) (Wikipedia: Disdyakis triacontahedron) | 62 | 120 | 120 × triangle | yes |
| 44 | [pentagonal hexecontahedron (dextro)](https://en.wikipedia.org/wiki/Pentagonal_hexecontahedron) | 92 | 60 | 60 × pentagon | yes |

### Johnson solids

All the other convex polyhedra with regular faces, J1 to J92. See also the [list of Johnson solids](https://en.wikipedia.org/wiki/List_of_Johnson_solids).

| No. | Polyhedron | Vertices | Faces | Kinds of face | Corrected |
|---|---|---|---|---|---|
| 45 | [square pyramid (J1)](https://en.wikipedia.org/wiki/Square_pyramid) | 5 | 5 | 4 × triangle, 1 × quadrilateral |  |
| 46 | [pentagonal pyramid (J2)](https://en.wikipedia.org/wiki/Pentagonal_pyramid) | 6 | 6 | 5 × triangle, 1 × pentagon |  |
| 47 | [triangular cupola (J3)](https://en.wikipedia.org/wiki/Triangular_cupola) | 9 | 8 | 4 × triangle, 3 × quadrilateral, 1 × hexagon |  |
| 48 | [square cupola (J4)](https://en.wikipedia.org/wiki/Square_cupola) | 12 | 10 | 4 × triangle, 5 × quadrilateral, 1 × octagon |  |
| 49 | [pentagonal cupola (J5)](https://en.wikipedia.org/wiki/Pentagonal_cupola) | 15 | 12 | 5 × triangle, 5 × quadrilateral, 1 × pentagon, 1 × decagon |  |
| 50 | [pentagonal rotunda (J6)](https://en.wikipedia.org/wiki/Pentagonal_rotunda) | 20 | 17 | 10 × triangle, 6 × pentagon, 1 × decagon |  |
| 51 | [elongated triangular pyramid (J7)](https://en.wikipedia.org/wiki/Elongated_triangular_pyramid) | 7 | 7 | 4 × triangle, 3 × quadrilateral |  |
| 52 | [elongated square pyramid (J8)](https://en.wikipedia.org/wiki/Elongated_square_pyramid) | 9 | 9 | 4 × triangle, 5 × quadrilateral |  |
| 53 | [elongated pentagonal pyramid (J9)](https://en.wikipedia.org/wiki/Elongated_pentagonal_pyramid) | 11 | 11 | 5 × triangle, 5 × quadrilateral, 1 × pentagon |  |
| 54 | [gyroelongated square pyramid (J10)](https://en.wikipedia.org/wiki/Gyroelongated_square_pyramid) | 9 | 13 | 12 × triangle, 1 × quadrilateral |  |
| 55 | [gyroelongated pentagonal pyramid (J11)](https://en.wikipedia.org/wiki/Gyroelongated_pentagonal_pyramid) | 11 | 16 | 15 × triangle, 1 × pentagon |  |
| 56 | [triangular dipyramid (J12)](https://en.wikipedia.org/wiki/Triangular_bipyramid) (Wikipedia: Triangular bipyramid) | 5 | 6 | 6 × triangle |  |
| 57 | [pentagonal dipyramid (J13)](https://en.wikipedia.org/wiki/Pentagonal_bipyramid) (Wikipedia: Pentagonal bipyramid) | 7 | 10 | 10 × triangle |  |
| 58 | [elongated triangular dipyramid (J14)](https://en.wikipedia.org/wiki/Elongated_triangular_bipyramid) (Wikipedia: Elongated triangular bipyramid) | 8 | 9 | 6 × triangle, 3 × quadrilateral |  |
| 59 | [elongated square dipyramid (J15)](https://en.wikipedia.org/wiki/Elongated_square_bipyramid) (Wikipedia: Elongated square bipyramid) | 10 | 12 | 8 × triangle, 4 × quadrilateral |  |
| 60 | [elongated pentagonal dipyramid (J16)](https://en.wikipedia.org/wiki/Elongated_pentagonal_bipyramid) (Wikipedia: Elongated pentagonal bipyramid) | 12 | 15 | 10 × triangle, 5 × quadrilateral |  |
| 61 | [gyroelongated square dipyramid (J17)](https://en.wikipedia.org/wiki/Gyroelongated_square_bipyramid) (Wikipedia: Gyroelongated square bipyramid) | 10 | 16 | 16 × triangle |  |
| 62 | [elongated triangular cupola (J18)](https://en.wikipedia.org/wiki/Elongated_triangular_cupola) | 15 | 14 | 4 × triangle, 9 × quadrilateral, 1 × hexagon |  |
| 63 | [elongated square cupola (J19)](https://en.wikipedia.org/wiki/Elongated_square_cupola) | 20 | 18 | 4 × triangle, 13 × quadrilateral, 1 × octagon |  |
| 64 | [elongated pentagonal cupola (J20)](https://en.wikipedia.org/wiki/Elongated_pentagonal_cupola) | 25 | 22 | 5 × triangle, 15 × quadrilateral, 1 × pentagon, 1 × decagon |  |
| 65 | [elongated pentagonal rotunda (J21)](https://en.wikipedia.org/wiki/Elongated_pentagonal_rotunda) | 30 | 27 | 10 × triangle, 10 × quadrilateral, 6 × pentagon, 1 × decagon | yes |
| 66 | [gyroelongated triangular cupola (J22)](https://en.wikipedia.org/wiki/Gyroelongated_triangular_cupola) | 15 | 20 | 16 × triangle, 3 × quadrilateral, 1 × hexagon | yes |
| 67 | [gyroelongated square cupola (J23)](https://en.wikipedia.org/wiki/Gyroelongated_square_cupola) | 20 | 26 | 20 × triangle, 5 × quadrilateral, 1 × octagon | yes |
| 68 | [gyroelongated pentagonal cupola (J24)](https://en.wikipedia.org/wiki/Gyroelongated_pentagonal_cupola) | 25 | 32 | 25 × triangle, 5 × quadrilateral, 1 × pentagon, 1 × decagon | yes |
| 69 | [gyroelongated pentagonal rotunda (J25)](https://en.wikipedia.org/wiki/Gyroelongated_pentagonal_rotunda) | 30 | 37 | 30 × triangle, 6 × pentagon, 1 × decagon | yes |
| 70 | [gyrobifastigium (J26)](https://en.wikipedia.org/wiki/Gyrobifastigium) | 8 | 8 | 4 × triangle, 4 × quadrilateral | yes |
| 71 | [triangular orthobicupola (J27)](https://en.wikipedia.org/wiki/Triangular_orthobicupola) | 12 | 14 | 8 × triangle, 6 × quadrilateral |  |
| 72 | [square orthobicupola (J28)](https://en.wikipedia.org/wiki/Square_orthobicupola) | 16 | 18 | 8 × triangle, 10 × quadrilateral |  |
| 73 | [square gyrobicupola (J29)](https://en.wikipedia.org/wiki/Square_gyrobicupola) | 16 | 18 | 8 × triangle, 10 × quadrilateral |  |
| 74 | [pentagonal orthobicupola (J30)](https://en.wikipedia.org/wiki/Pentagonal_orthobicupola) | 20 | 22 | 10 × triangle, 10 × quadrilateral, 2 × pentagon |  |
| 75 | [pentagonal gyrobicupola (J31)](https://en.wikipedia.org/wiki/Pentagonal_gyrobicupola) | 20 | 22 | 10 × triangle, 10 × quadrilateral, 2 × pentagon |  |
| 76 | [pentagonal orthocupolarotunda (J32)](https://en.wikipedia.org/wiki/Pentagonal_orthocupolarotunda) | 25 | 27 | 15 × triangle, 5 × quadrilateral, 7 × pentagon | yes |
| 77 | [pentagonal gyrocupolarotunda (J33)](https://en.wikipedia.org/wiki/Pentagonal_gyrocupolarotunda) | 25 | 27 | 15 × triangle, 5 × quadrilateral, 7 × pentagon |  |
| 78 | [pentagonal orthobirotunda (J34)](https://en.wikipedia.org/wiki/Pentagonal_orthobirotunda) | 30 | 32 | 20 × triangle, 12 × pentagon |  |
| 79 | [elongated triangular orthobicupola (J35)](https://en.wikipedia.org/wiki/Elongated_triangular_orthobicupola) | 18 | 20 | 8 × triangle, 12 × quadrilateral |  |
| 80 | [elongated triangular gyrobicupola (J36)](https://en.wikipedia.org/wiki/Elongated_triangular_gyrobicupola) | 18 | 20 | 8 × triangle, 12 × quadrilateral |  |
| 81 | [elongated square gyrobicupola (J37)](https://en.wikipedia.org/wiki/Elongated_square_gyrobicupola) | 24 | 26 | 8 × triangle, 18 × quadrilateral | yes |
| 82 | [elongated pentagonal orthobicupola (J38)](https://en.wikipedia.org/wiki/Elongated_pentagonal_orthobicupola) | 30 | 32 | 10 × triangle, 20 × quadrilateral, 2 × pentagon |  |
| 83 | [elongated pentagonal gyrobicupola (J39)](https://en.wikipedia.org/wiki/Elongated_pentagonal_gyrobicupola) | 30 | 32 | 10 × triangle, 20 × quadrilateral, 2 × pentagon |  |
| 84 | [elongated pentagonal orthocupolarotunda (J40)](https://en.wikipedia.org/wiki/Elongated_pentagonal_orthocupolarotunda) | 35 | 37 | 15 × triangle, 15 × quadrilateral, 7 × pentagon |  |
| 85 | [elongated pentagonal gyrocupolarotunda (J41)](https://en.wikipedia.org/wiki/Elongated_pentagonal_gyrocupolarotunda) | 35 | 37 | 15 × triangle, 15 × quadrilateral, 7 × pentagon |  |
| 86 | [elongated pentagonal orthobirotunda (J42)](https://en.wikipedia.org/wiki/Elongated_pentagonal_orthobirotunda) | 40 | 42 | 20 × triangle, 10 × quadrilateral, 12 × pentagon |  |
| 87 | [elongated pentagonal gyrobirotunda (J43)](https://en.wikipedia.org/wiki/Elongated_pentagonal_gyrobirotunda) | 40 | 42 | 20 × triangle, 10 × quadrilateral, 12 × pentagon |  |
| 88 | [gyroelongated triangular bicupola (J44)](https://en.wikipedia.org/wiki/Gyroelongated_triangular_bicupola) | 18 | 26 | 20 × triangle, 6 × quadrilateral |  |
| 89 | [gyroelongated square bicupola (J45)](https://en.wikipedia.org/wiki/Gyroelongated_square_bicupola) | 24 | 34 | 24 × triangle, 10 × quadrilateral |  |
| 90 | [gyroelongated pentagonal bicupola (J46)](https://en.wikipedia.org/wiki/Gyroelongated_pentagonal_bicupola) | 30 | 42 | 30 × triangle, 10 × quadrilateral, 2 × pentagon |  |
| 91 | [gyroelongated pentagonal cupolarotunda (J47)](https://en.wikipedia.org/wiki/Gyroelongated_pentagonal_cupolarotunda) | 35 | 47 | 35 × triangle, 5 × quadrilateral, 7 × pentagon |  |
| 92 | [gyroelongated pentagonal birotunda (J48)](https://en.wikipedia.org/wiki/Gyroelongated_pentagonal_birotunda) | 40 | 52 | 40 × triangle, 12 × pentagon |  |
| 93 | [augmented triangular prism (J49)](https://en.wikipedia.org/wiki/Augmented_triangular_prism) | 7 | 8 | 6 × triangle, 2 × quadrilateral |  |
| 94 | [biaugmented triangular prism (J50)](https://en.wikipedia.org/wiki/Biaugmented_triangular_prism) | 8 | 11 | 10 × triangle, 1 × quadrilateral |  |
| 95 | [triaugmented triangular prism (J51)](https://en.wikipedia.org/wiki/Triaugmented_triangular_prism) | 9 | 14 | 14 × triangle |  |
| 96 | [augmented pentagonal prism (J52)](https://en.wikipedia.org/wiki/Augmented_pentagonal_prism) | 11 | 10 | 4 × triangle, 4 × quadrilateral, 2 × pentagon |  |
| 97 | [biaugmented pentagonal prism (J53)](https://en.wikipedia.org/wiki/Biaugmented_pentagonal_prism) | 12 | 13 | 8 × triangle, 3 × quadrilateral, 2 × pentagon |  |
| 98 | [augmented hexagonal prism (J54)](https://en.wikipedia.org/wiki/Augmented_hexagonal_prism) | 13 | 11 | 4 × triangle, 5 × quadrilateral, 2 × hexagon |  |
| 99 | [parabiaugmented hexagonal prism (J55)](https://en.wikipedia.org/wiki/Parabiaugmented_hexagonal_prism) | 14 | 14 | 8 × triangle, 4 × quadrilateral, 2 × hexagon |  |
| 100 | [metabiaugmented hexagonal prism (J56)](https://en.wikipedia.org/wiki/Metabiaugmented_hexagonal_prism) | 14 | 14 | 8 × triangle, 4 × quadrilateral, 2 × hexagon |  |
| 101 | [triaugmented hexagonal prism (J57)](https://en.wikipedia.org/wiki/Triaugmented_hexagonal_prism) | 15 | 17 | 12 × triangle, 3 × quadrilateral, 2 × hexagon |  |
| 102 | [augmented dodecahedron (J58)](https://en.wikipedia.org/wiki/Augmented_dodecahedron) | 21 | 16 | 5 × triangle, 11 × pentagon |  |
| 103 | [parabiaugmented dodecahedron (J59)](https://en.wikipedia.org/wiki/Parabiaugmented_dodecahedron) | 22 | 20 | 10 × triangle, 10 × pentagon |  |
| 104 | [metabiaugmented dodecahedron (J60)](https://en.wikipedia.org/wiki/Metabiaugmented_dodecahedron) | 22 | 20 | 10 × triangle, 10 × pentagon |  |
| 105 | [triaugmented dodecahedron (J61)](https://en.wikipedia.org/wiki/Triaugmented_dodecahedron) | 23 | 24 | 15 × triangle, 9 × pentagon |  |
| 106 | [metabidiminished icosahedron (J62)](https://en.wikipedia.org/wiki/Metabidiminished_icosahedron) | 10 | 12 | 10 × triangle, 2 × pentagon |  |
| 107 | [tridiminished icosahedron (J63)](https://en.wikipedia.org/wiki/Tridiminished_icosahedron) | 9 | 8 | 5 × triangle, 3 × pentagon |  |
| 108 | [augmented tridiminished icosahedron (J64)](https://en.wikipedia.org/wiki/Augmented_tridiminished_icosahedron) | 10 | 10 | 7 × triangle, 3 × pentagon | yes |
| 109 | [augmented truncated tetrahedron (J65)](https://en.wikipedia.org/wiki/Augmented_truncated_tetrahedron) | 15 | 14 | 8 × triangle, 3 × quadrilateral, 3 × hexagon |  |
| 110 | [augmented truncated cube (J66)](https://en.wikipedia.org/wiki/Augmented_truncated_cube) | 28 | 22 | 12 × triangle, 5 × quadrilateral, 5 × octagon |  |
| 111 | [biaugmented truncated cube (J67)](https://en.wikipedia.org/wiki/Biaugmented_truncated_cube) | 32 | 30 | 16 × triangle, 10 × quadrilateral, 4 × octagon |  |
| 112 | [augmented truncated dodecahedron (J68)](https://en.wikipedia.org/wiki/Augmented_truncated_dodecahedron) | 65 | 42 | 25 × triangle, 5 × quadrilateral, 1 × pentagon, 11 × decagon |  |
| 113 | [parabiaugmented truncated dodecahedron (J69)](https://en.wikipedia.org/wiki/Parabiaugmented_truncated_dodecahedron) | 70 | 52 | 30 × triangle, 10 × quadrilateral, 2 × pentagon, 10 × decagon |  |
| 114 | [metabiaugmented truncated dodecahedron (J70)](https://en.wikipedia.org/wiki/Metabiaugmented_truncated_dodecahedron) | 70 | 52 | 30 × triangle, 10 × quadrilateral, 2 × pentagon, 10 × decagon |  |
| 115 | [triaugmented truncated dodecahedron (J71)](https://en.wikipedia.org/wiki/Triaugmented_truncated_dodecahedron) | 75 | 62 | 35 × triangle, 15 × quadrilateral, 3 × pentagon, 9 × decagon | yes |
| 116 | [gyrate rhombicosidodecahedron (J72)](https://en.wikipedia.org/wiki/Gyrate_rhombicosidodecahedron) | 60 | 62 | 20 × triangle, 30 × quadrilateral, 12 × pentagon | yes |
| 117 | [parabigyrate rhombicosidodecahedron (J73)](https://en.wikipedia.org/wiki/Parabigyrate_rhombicosidodecahedron) | 60 | 62 | 20 × triangle, 30 × quadrilateral, 12 × pentagon | yes |
| 118 | [metabigyrate rhombicosidodecahedron (J74)](https://en.wikipedia.org/wiki/Metabigyrate_rhombicosidodecahedron) | 60 | 62 | 20 × triangle, 30 × quadrilateral, 12 × pentagon | yes |
| 119 | [trigyrate rhombicosidodecahedron (J75)](https://en.wikipedia.org/wiki/Trigyrate_rhombicosidodecahedron) | 60 | 62 | 20 × triangle, 30 × quadrilateral, 12 × pentagon | yes |
| 120 | [diminished rhombicosidodecahedron (J76)](https://en.wikipedia.org/wiki/Diminished_rhombicosidodecahedron) | 55 | 52 | 15 × triangle, 25 × quadrilateral, 11 × pentagon, 1 × decagon |  |
| 121 | [paragyrate diminished rhombicosidodecahedron (J77)](https://en.wikipedia.org/wiki/Paragyrate_diminished_rhombicosidodecahedron) | 55 | 52 | 15 × triangle, 25 × quadrilateral, 11 × pentagon, 1 × decagon |  |
| 122 | [metagyrate diminished rhombicosidodecahedron (J78)](https://en.wikipedia.org/wiki/Metagyrate_diminished_rhombicosidodecahedron) | 55 | 52 | 15 × triangle, 25 × quadrilateral, 11 × pentagon, 1 × decagon |  |
| 123 | [bigyrate diminished rhombicosidodecahedron (J79)](https://en.wikipedia.org/wiki/Bigyrate_diminished_rhombicosidodecahedron) | 55 | 52 | 15 × triangle, 25 × quadrilateral, 11 × pentagon, 1 × decagon |  |
| 124 | [parabidiminished rhombicosidodecahedron (J80)](https://en.wikipedia.org/wiki/Parabidiminished_rhombicosidodecahedron) | 50 | 42 | 10 × triangle, 20 × quadrilateral, 10 × pentagon, 2 × decagon |  |
| 125 | [metabidiminished rhombicosidodecahedron (J81)](https://en.wikipedia.org/wiki/Metabidiminished_rhombicosidodecahedron) | 50 | 42 | 10 × triangle, 20 × quadrilateral, 10 × pentagon, 2 × decagon |  |
| 126 | [gyrate bidiminished rhombicosidodecahedron (J82)](https://en.wikipedia.org/wiki/Gyrate_bidiminished_rhombicosidodecahedron) | 50 | 42 | 10 × triangle, 20 × quadrilateral, 10 × pentagon, 2 × decagon |  |
| 127 | [tridiminished rhombicosidodecahedron (J83)](https://en.wikipedia.org/wiki/Tridiminished_rhombicosidodecahedron) | 45 | 32 | 5 × triangle, 15 × quadrilateral, 9 × pentagon, 3 × decagon |  |
| 128 | [snub disphenoid (J84)](https://en.wikipedia.org/wiki/Snub_disphenoid) | 8 | 12 | 12 × triangle | yes |
| 129 | [snub square antiprism (J85)](https://en.wikipedia.org/wiki/Snub_square_antiprism) | 16 | 26 | 24 × triangle, 2 × quadrilateral | yes |
| 130 | [sphenocorona (J86)](https://en.wikipedia.org/wiki/Sphenocorona) | 10 | 14 | 12 × triangle, 2 × quadrilateral | yes |
| 131 | [augmented sphenocorona (J87)](https://en.wikipedia.org/wiki/Augmented_sphenocorona) | 11 | 17 | 16 × triangle, 1 × quadrilateral | yes |
| 132 | [sphenomegacorona (J88)](https://en.wikipedia.org/wiki/Sphenomegacorona) | 12 | 18 | 16 × triangle, 2 × quadrilateral | yes |
| 133 | [hebesphenomegacorona (J89)](https://en.wikipedia.org/wiki/Hebesphenomegacorona) | 14 | 21 | 18 × triangle, 3 × quadrilateral | yes |
| 134 | [disphenocingulum (J90)](https://en.wikipedia.org/wiki/Disphenocingulum) | 16 | 24 | 20 × triangle, 4 × quadrilateral | yes |
| 135 | [bilunabirotunda (J91)](https://en.wikipedia.org/wiki/Bilunabirotunda) | 14 | 14 | 8 × triangle, 2 × quadrilateral, 4 × pentagon | yes |
| 136 | [triangular hebesphenorotunda (J92)](https://en.wikipedia.org/wiki/Triangular_hebesphenorotunda) | 18 | 20 | 13 × triangle, 3 × quadrilateral, 3 × pentagon, 1 × hexagon | yes |

### Other polyhedra

Given by their visible facets.

| No. | Polyhedron | Vertices | Faces | Kinds of face | Corrected |
|---|---|---|---|---|---|
| 137 | [tetrahemihexahedron](https://en.wikipedia.org/wiki/Tetrahemihexahedron) | 7 | 16 | 16 × triangle | yes |
| 138 | [octahemioctahedron](https://en.wikipedia.org/wiki/Octahemioctahedron) | 13 | 32 | 32 × triangle | yes |
| 139 | [small ditrigonal icosidodecahedron](https://en.wikipedia.org/wiki/Small_ditrigonal_icosidodecahedron) | 80 | 72 | 60 × triangle, 12 × star decagon |  |
| 140 | [dodecadodecahedron](https://en.wikipedia.org/wiki/Dodecadodecahedron) | 110 | 72 | 60 × quadrilateral, 12 × star decagon |  |
| 141 | [echidnahedron](https://en.wikipedia.org/wiki/Final_stellation_of_the_icosahedron) (Wikipedia: Final stellation of the icosahedron) | 92 | 180 | 180 × triangle |  |
