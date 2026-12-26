"""Plot helpers for the 2-D (r, z) fields of core/model2d.py.

The model grid is body-fitted (xi = r / R(z)); for Plotly contours the fields
are resampled on a regular (x, z) grid of the vertical section, mirrored about
the axis (x from -R to +R), with None outside the furnace wall.
"""

import numpy as np

from .schema import chart

FURNACE_COLORSCALE = [[t / 2100, c] for t, c in [
    (0, "rgb(11,11,38)"), (150, "rgb(42,11,87)"), (350, "rgb(92,18,110)"), (550, "rgb(138,34,106)"),
    (750, "rgb(183,55,89)"), (950, "rgb(221,81,56)"), (1150, "rgb(243,120,25)"), (1350, "rgb(252,165,10)"),
    (1650, "rgb(246,215,70)"), (2100, "rgb(252,255,164)")]]


def section_grid(f, values, nx=61):
    """values[nz][nr] on the model grid -> (xs, zs, grid) mirrored section."""
    xi = np.asarray(f["xi"])
    zc = np.asarray(f["z"])
    Rc = np.asarray(f["R"])
    V = np.asarray(values, float)
    Rmax = float(Rc.max())
    xs = np.linspace(-Rmax, Rmax, nx)
    grid = []
    for k in range(len(zc)):
        row = []
        for x in xs:
            s = abs(x) / Rc[k]
            if s > 1.0 + 1e-9:
                row.append(None)
            else:
                row.append(round(float(np.interp(s, xi, V[k])), 3))
        grid.append(row)
    return [round(float(x), 3) for x in xs], [round(float(z), 3) for z in zc], grid


def wall_trace(f):
    """Furnace wall outline over the model domain (both sides)."""
    zc, Rc = f["z"], f["R"]
    return {"type": "scatter", "x": [-r for r in Rc] + [None] + list(Rc), "y": list(zc) + [None] + list(zc),
            "mode": "lines", "line": {"color": "#9aa3ad", "width": 2}, "hoverinfo": "skip", "showlegend": False}


def contour_chart(cid, title, f, values, *, colorscale="Viridis", zmin=None, zmax=None, step=None,
                  unit="", note="", extra=(), height=620, labels=True):
    xs, zs, grid = section_grid(f, values)
    c = {"type": "contour", "x": xs, "y": zs, "z": grid, "colorscale": colorscale, "connectgaps": False,
         "colorbar": {"title": unit}, "line": {"width": 0.5, "color": "rgba(255,255,255,0.35)"},
         "hovertemplate": "r %{x:.2f} m<br>z %{y:.2f} m<br>%{z:.1f} " + unit + "<extra></extra>"}
    if zmin is not None:
        c["zmin"], c["zmax"] = zmin, zmax
    if step:
        c["contours"] = {"start": zmin, "end": zmax, "size": step, "showlabels": labels,
                         "labelfont": {"size": 10, "color": "white"}}
    data = [c] + list(extra) + [wall_trace(f)]
    return chart(cid, title, data, {"height": height, "xaxis": {"title": "Radius (m)", "scaleanchor": "y"},
                                    "yaxis": {"title": "Height above hearth floor (m)"}, "showlegend": True,
                                    "legend": {"orientation": "h", "y": -0.12}}, note=note)


def isotherm_lines(f, values, levels, color="#7CFC9A", name="Cohesive zone", dash="dash"):
    """Contour-only overlay (e.g. softening and melting isotherms)."""
    xs, zs, grid = section_grid(f, values)
    lo, hi = min(levels), max(levels)
    return {"type": "contour", "x": xs, "y": zs, "z": grid, "showscale": False, "hoverinfo": "skip",
            "contours": {"coloring": "none", "start": lo, "end": hi, "size": max(hi - lo, 1e-6)},
            "line": {"width": 3, "color": color, "dash": dash}, "name": name, "showlegend": True}


def flow_arrows(f, every_r=2, every_z=4, scale=1.4, color="rgba(255,255,255,0.85)"):
    """Gas mass-flux vectors (Gr, Gz) drawn as line segments with a head, both halves of the section."""
    xi, zc, Rc = np.asarray(f["xi"]), np.asarray(f["z"]), np.asarray(f["R"])
    Gr, Gz = np.asarray(f["Gr"]), np.asarray(f["Gz"])
    Gm = float(np.percentile(np.hypot(Gr, Gz), 90)) or 1.0
    xs, ys = [], []
    for k in range(1, len(zc) - 1, every_z):
        for j in range(0, len(xi), every_r):
            r = xi[j] * Rc[k]
            gr, gz = Gr[k, j] / Gm * scale, Gz[k, j] / Gm * scale
            for sgn in (1, -1):
                x0, y0 = sgn * r, zc[k]
                x1, y1 = x0 + sgn * gr, y0 + gz
                L = max(np.hypot(x1 - x0, y1 - y0), 1e-6)
                ux, uy = (x1 - x0) / L, (y1 - y0) / L
                h = min(0.35, 0.4 * L)
                xs += [x0, x1, None, x1, x1 - h * (ux * 0.87 - uy * 0.5), None,
                       x1, x1 - h * (ux * 0.87 + uy * 0.5), None]
                ys += [y0, y1, None, y1, y1 - h * (uy * 0.87 + ux * 0.5), None,
                       y1, y1 - h * (uy * 0.87 - ux * 0.5), None]
    return {"type": "scatter", "x": [None if v is None else round(float(v), 3) for v in xs],
            "y": [None if v is None else round(float(v), 3) for v in ys], "mode": "lines",
            "line": {"color": color, "width": 1.3}, "name": "Gas flow (mass flux)", "hoverinfo": "skip"}


def cohesive_geometry(f, t_soft, t_melt):
    """Heights (m) of the softening and melting isotherms in every ring -> apex, root, thickness."""
    zc = np.asarray(f["z"])
    t = np.asarray(f["t"])
    out = []
    for j in range(t.shape[1]):
        col = t[:, j]

        def z_cross(T):
            for k in range(len(zc) - 1, 0, -1):         # from the top down
                if col[k] < T <= col[k - 1]:
                    return float(zc[k] + (T - col[k]) * (zc[k - 1] - zc[k]) / (col[k - 1] - col[k]))
            return None if col.max() < T else float(zc[-1])
        out.append((z_cross(t_soft), z_cross(t_melt)))
    return out
