# SPDX-License-Identifier: LGPL-2.1-or-later
"""Compatibility with documents saved by versions before 1.2.0, which import the
proxy classes from here. Saving such a document again updates it.
"""

from freecad.netlib_polyhedra.polyhedron import (  # noqa: F401
    NetlibPolyhedron_FP,
    ViewProviderNetlibPolyhedron,
    make_polyhedron,
)
