# -*- coding: utf-8 -*-
"""To‘palang | Print edition v2 | Figures 1–6 and S1 | 2001–2024
QGIS Python Editor -> Open Script -> Run Script. Start with Tupalang.qgz.
A ready project is included. No edits to the active project, layers or input files.
Use the dialog to choose one layout or all seven, or build a separate project.
Dependencies for maps, PDF and PNG: QGIS and the Python standard library.
Optional CMYK TIFF: Pillow/ImageCms and a CMYK output profile. See OQING.txt.
"""

import csv
import gc
import inspect
import io
import math
import os
import traceback
from datetime import datetime
from html import escape
from pathlib import Path
from zipfile import ZipFile

from qgis.core import (
    Qgis,
    QgsColorRampShader,
    QgsCoordinateReferenceSystem,
    QgsFillSymbol,
    QgsGraduatedSymbolRenderer,
    QgsLayoutExporter,
    QgsLayoutItemMap,
    QgsLayoutItemMapGrid,
    QgsLayoutItemPicture,
    QgsLayoutPoint,
    QgsLayoutRenderContext,
    QgsLayoutSize,
    QgsLineSymbol,
    QgsMarkerSymbol,
    QgsPrintLayout,
    QgsProject,
    QgsRasterLayer,
    QgsRasterShader,
    QgsRectangle,
    QgsReferencedRectangle,
    QgsRendererRange,
    QgsSingleBandPseudoColorRenderer,
    QgsTextFormat,
    QgsVectorLayer,
)
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QVBoxLayout,
)

# Change these steps in degrees, then use "Qayta qurish" to make a NEW .qgz.
# Each pair is (longitude, latitude) in WGS 84. Extents and scale bars remain metric.
GRATICULE = {"1a": (5.0, 2.0), "1b": (1.0, 0.5), "1c": (0.25, 0.25), "1d": (0.25, 0.25)}
GRID_FONT_PT = 8.0
FONT = "Arial"
NAMES = ("Fig1", "Fig2", "Fig3", "Fig4", "Fig5", "Fig6", "FigS1")
TITLES = (
    "Study area",
    "Rainfall erosivity",
    "Soil and terrain",
    "Snow and exposure",
    "Soil loss and field priorities",
    "Site selection sensitivity",
    "Year omissions",
)


def ensure(ok, detail):
    if not ok:
        raise ValueError(detail)


def stamp():
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")


def table(root, name):
    p = root / "data" / "tables" / (name + ".csv")
    with p.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def enumv(owner, old, modern, key, numerical=None):
    # QGIS 4 moves map grid enums from QgsLayoutItemMapGrid to Qgis.
    for typ in (getattr(Qgis, modern, None), getattr(owner, old, None), owner):
        if typ is not None and hasattr(typ, key):
            return getattr(typ, key)
    if numerical is not None and hasattr(Qgis, modern):
        return getattr(Qgis, modern)(numerical)
    raise RuntimeError("QGIS enum: " + modern + "." + key)


def graticule(m, code):
    G = QgsLayoutItemMapGrid
    grid = G("WGS 84 | " + code, m)
    m.grids().addGrid(grid)
    grid.setEnabled(True)
    grid.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
    ix, iy = GRATICULE[code]
    ensure(ix > 0 and iy > 0, "Grid step must be positive")
    grid.setIntervalX(ix)
    grid.setIntervalY(iy)
    grid.setStyle(enumv(G, "GridStyle", "MapGridStyle", "Solid", 0))
    # Thin dashed meridians and parallels. Light underlay on relief/dark data.
    loc = code in ("1a", "1b")
    line = QgsLineSymbol.createSimple(
        {
            "line_style": "dash",
            "line_width": "0.18",
            "line_color": "64,87,101,112" if loc else "38,65,80,165",
            "capstyle": "flat",
        }
    )
    if not loc:
        edge = QgsLineSymbol.createSimple(
            {
                "line_style": "solid",
                "line_width": "0.25",
                "line_color": "255,255,255,142",
                "capstyle": "flat",
            }
        )
        edge.appendSymbolLayer(line.symbolLayer(0).clone())
        line = edge
    grid.setLineSymbol(line)
    fmt = QgsTextFormat()
    fmt.setFont(QFont(FONT))
    fmt.setSize(GRID_FONT_PT)
    fmt.setColor(QColor("#274859"))
    if hasattr(grid, "setAnnotationTextFormat"):
        grid.setAnnotationTextFormat(fmt)
    else:
        font = QFont(FONT)
        font.setPointSizeF(GRID_FONT_PT)
        grid.setAnnotationFont(font)
        grid.setAnnotationFontColor(QColor("#274859"))
    grid.setAnnotationEnabled(True)
    grid.setAnnotationFormat(
        enumv(
            G,
            "AnnotationFormat",
            "MapGridAnnotationFormat",
            "DecimalWithSuffix" if code == "1a" else "DegreeMinute",
            3 if code == "1a" else 1,
        )
    )
    grid.setAnnotationPrecision(0)
    if code == "1a":
        grid.setOffsetY(1.0)
        grid.setOffsetX(2.0)
    else:
        grid.setAnnotationFormat(
            enumv(G, "AnnotationFormat", "MapGridAnnotationFormat", "CustomFormat", 8)
        )
        grid.setAnnotationExpression(
            "to_string(floor(abs(@grid_number) + 0.00000001)) || '°' || "
            "lpad(to_string(round(abs(@grid_number) * 60) % 60), 2, '0') || '′' || "
            "if(@grid_axis = 'x', 'E', 'N')"
        )
    grid.setAnnotationFrameDistance(1.05)
    for num, (side, disp, val) in enumerate(
        [
            ("Left", "LatitudeOnly", 1),
            ("Right", "HideAll", 3),
            ("Bottom", "LongitudeOnly", 2),
            ("Top", "HideAll", 3),
        ]
    ):
        edge = enumv(G, "BorderSide", "MapGridBorderSide", side, num)
        grid.setAnnotationDisplay(
            enumv(G, "DisplayMode", "MapGridComponentVisibility", disp, val), edge
        )
        grid.setAnnotationPosition(
            enumv(G, "AnnotationPosition", "MapGridAnnotationPosition", "OutsideMapFrame", 1), edge
        )
        grid.setAnnotationDirection(
            enumv(G, "AnnotationDirection", "MapGridAnnotationDirection", "Horizontal", 0), edge
        )
    m.updateBoundingRect()
    m.update()


ink = "#182F39"
muted = "#425E69"
teal = "#047567"
blue = "#075E78"
orange = "#AD490D"
violet = "#673D91"
gray = "#D4DADB"
pale = "#EFF4F3"
WHITE = "#FFFFFF"
soil = ["#FFF2BC", "#FFD07C", "#F29445", "#C55320", "#782815"]
ls = ["#FFF4B5", "#99D6BB", "#40A9B7", "#2367A3", "#252358"]
loss = ["#FFF1B6", "#FEC477", "#FC934A", "#E95230", "#BF2137", "#850F43", "#480B32"]
rain = ["#F3FBC3", "#B5E6B7", "#69CFBE", "#35A3BD", "#2367A7", "#202E70"]
spec = {
    "elevation": (
        "Elevation, m",
        [400, 1000, 1500, 2000, 2500, 3100, 3800, 4600],
        ["#FFF2C2", "#DFE3A4", "#AEC989", "#80B387", "#65967E", "#65765B", "#735143", "#472A2A"],
        False,
    ),
    "area_ha": (
        "Mean eligible area, ha",
        [0, 1.25, 2.5, 3.75, 5, 6.25],
        ["#FDF3C9", "#B9E1BA", "#66C9AE", "#248AA0", "#365B90", "#34215F"],
        False,
    ),
    "sand": ("Sand, %", [10, 22.5, 35, 47.5, 60], soil, False),
    "silt": ("Silt, %", [10, 22.5, 35, 47.5, 60], soil, False),
    "soc": (
        "Soil organic carbon, %",
        [0, 3, 6, 9, 13],
        ["#FFF8CC", "#B1E2AB", "#4ABB87", "#10785D", "#003E39"],
        False,
    ),
    "K": (
        "Surface erodibility K",
        [0.029, 0.032, 0.035, 0.038, 0.041, 0.044],
        ["#FCF2ED", "#E2C9D7", "#C491BC", "#955290", "#66285F", "#3D133D"],
        False,
    ),
    "ls_area": ("LS by area", [0, 1, 10, 50, 100, 400], ls, True),
    "ls_path": ("LS by path", [0, 1, 10, 50, 100, 400], ls, True),
    "rate_low": ("Lower loss, t ha⁻¹ yr⁻¹", [0, 10, 25, 50, 100, 200, 400, 1200], loss, True),
    "rate_high": ("Upper loss, t ha⁻¹ yr⁻¹", [0, 10, 25, 50, 100, 200, 400, 1200], loss, True),
    "unknown_R": (
        "Unknown share of R, %",
        [0, 15, 30, 45, 65],
        ["#FFF5C8", "#FBC378", "#ED7650", "#B62540", "#660A37"],
        False,
    ),
    "stream": ("Drainage cells, upstream area ≥10 km²", [0, 1], ["#005085", "#005085"], False),
    "cal": ("Adjusted IMERG", [0, 50, 100, 150, 200, 300, 400], rain, True),
    "uncal": ("Unadjusted IMERG", [0, 50, 100, 150, 200, 300, 400], rain, True),
}


def fill(c, edge=None, thick=0.2):
    return QgsFillSymbol.createSimple(
        {
            "style": "solid" if c else "no",
            "color": c or WHITE,
            "outline_style": "solid" if edge else "no",
            "outline_color": edge or WHITE,
            "outline_width": str(thick),
            "joinstyle": "round",
        }
    )


def marker(m, c, sz, edge=WHITE, th=0.18):
    return QgsMarkerSymbol.createSimple(
        {
            "name": m,
            "size": str(sz),
            "color": c,
            "outline_color": edge,
            "outline_width": str(th),
            "outline_style": "solid",
        }
    )


def scale_label(a, b, i):
    return ("[" if not i else "(") + ("%g, %g]" % (a, b))


def style_raster(l, k):
    t, levels, colors, discrete = spec[k]
    f = QgsColorRampShader()
    f.setMinimumValue(levels[0])
    f.setMaximumValue(levels[-1])
    f.setColorRampType(
        Qgis.ShaderInterpolationMethod.Discrete if discrete else Qgis.ShaderInterpolationMethod.Linear
    )
    entries = []
    for i, c in enumerate(colors):
        edge = levels[i + int(discrete)]
        label = scale_label(levels[i], edge, i) if discrete else "%g" % edge
        entries.append(QgsColorRampShader.ColorRampItem(edge, QColor(c), label))
    f.setColorRampItemList(entries)
    f.setClip(False)
    sh = QgsRasterShader(levels[0], levels[-1])
    sh.setRasterShaderFunction(f)
    rend = QgsSingleBandPseudoColorRenderer(l.dataProvider(), 1, sh)
    rend.setClassificationMin(levels[0])
    rend.setClassificationMax(levels[-1])
    l.setRenderer(rend)


def layers(P, root, vectors):
    """Keep layout layer order independent of the interactive canvas."""
    gp = str(vectors / "study.gpkg")
    L = {}
    tree = P.layerTreeRoot()
    groups = {
        k: tree.addGroup(k)
        for k in [
            "Survey sites",
            "Basin and IMERG grid",
            "Mapped variables",
            "Locators",
            "Cartographic masks",
        ]
    }

    def add(key, l, group, visible=False):
        if not l.isValid():
            raise ValueError("Cannot read " + key + " from " + l.source())
        P.addMapLayer(l, False)
        node = groups[group].addLayer(l)
        node.setItemVisibilityChecked(visible)
        node.setExpanded(False)
        L[key] = l
        return l

    def vector(k, src, name, symbol=None, filtr="", group="Basin and IMERG grid", vis=False):
        container = str(vectors / "drainage.gpkg") if src == "drainage" else gp
        layer = QgsVectorLayer(container + "|layername=" + src, name, "ogr")
        if filtr and not layer.setSubsetString(filtr):
            raise ValueError(filtr)
        if symbol:
            layer.renderer().setSymbol(symbol)
        return add(k, layer, group, vis)

    vector(
        "pilot",
        "candidates58",
        "5c  Pilot centres (12)",
        marker("circle", "0,0,0,0", 3.02, ink, 0.26),
        '"pilot" = 1',
        "Survey sites",
    )
    vector(
        "robust",
        "candidates58",
        "5c  Selected in 588 (42)",
        marker("circle", teal, 1.74),
        '"crossed_robust" = 1',
        "Survey sites",
    )
    vector(
        "sensitive",
        "candidates58",
        "5c  Sensitive (16)",
        marker("diamond", orange, 2.07),
        '"crossed_robust" = 0',
        "Survey sites",
    )
    for k, label, sym in [
        ("orig90", "Original, at least 90% (2)", marker("diamond", orange, 1.68, WHITE, 0.18)),
        ("new90", "Additional, at least 90% (3)", marker("square", violet, 1.98)),
        ("strict", "All years and gradients (4)", marker("triangle", blue, 2.35)),
        ("other", "Other original cells (36)", marker("circle", "#A9B9BF", 1.18, "#425961", 0.18)),
    ]:
        vector(k, "centres45", "6b  " + label, sym, '"symbol" = ' + repr(k), "Survey sites")
    # Alternate symbol sizes in the 5c detail. Each layer reads the original file.
    clip_filter = '"E" >= 411250 AND "E" <= 415250 AND "N" >= 4298000 AND "N" <= 4302500'
    for key, what, query, sym, n in [
        ("pilot_in", "pilot sites", '"pilot" = 1', marker("circle", "0,0,0,0", 1.72, ink, 0.18), 4),
        (
            "robust_in",
            "selected",
            '"crossed_robust" = 1',
            marker("circle", teal, 0.83, teal, 0.18),
            9,
        ),
        (
            "sensitive_in",
            "sensitive",
            '"crossed_robust" = 0',
            marker("diamond", orange, 1.04, orange, 0.18),
            2,
        ),
    ]:
        vector(
            key,
            "candidates58",
            "5c  Detail | " + what + " (" + str(n) + ")",
            sym,
            clip_filter + " AND " + query,
            "Survey sites",
        )
        ensure(L[key].featureCount() == n, "Unexpected number of sites in 5c detail")
    vector("outline", "basin", "Tupalang basin", fill(None, ink, 0.24), vis=True)
    vector(
        "drain",
        "drainage",
        "MERIT Hydro | cell footprints",
        fill("#004C7D", "#004C7D", 0.18),
        vis=True,
    )
    vector("grid", "imerg", "Native 0.1° cells (51)", fill(None, "#8594A1", 0.18))
    # A transparent centre and a white surround clip display pixels at the true basin outline.
    vector("clip", "outside", "Outside basin", fill(WHITE), group="Cartographic masks", vis=True)
    for k, (title, bounds, cs, _disc) in spec.items():
        if k in ("cal", "uncal"):
            l = vector(k, "imerg", title, group="Mapped variables")
            ranges = [
                QgsRendererRange(
                    bounds[i],
                    bounds[i + 1],
                    fill(c, "#426272", 0.18),
                    scale_label(bounds[i], bounds[i + 1], i),
                )
                for i, c in enumerate(cs)
            ]
            l.setRenderer(QgsGraduatedSymbolRenderer(k, ranges))
        else:
            l = QgsRasterLayer(str(root / "data/maps" / (k + ".tif")), title, "gdal")
            add(k, l, "Mapped variables", k == "elevation")
            style_raster(l, k)
    # In the interactive layer tree the drainage layer belongs above elevation.
    g = groups["Mapped variables"]
    node = g.findLayer(L["stream"].id())
    g.insertChildNode(0, node.clone())
    g.removeChildNode(node)
    vector("empty", "basin", "Unclassified background", fill(gray), group="Cartographic masks")
    vector("sitesbg", "basin", "Site map background", fill(pale), group="Cartographic masks")
    for k, src, label, c, e in [
        ("loc", "basin_locator", "Basin in Uzbekistan", teal, ink),
        ("su", "province", "Surkhandarya highlight", "#E9B65F", ink),
        ("uz", "country", "Uzbekistan", "#E5ECEC", muted),
        ("locb", "basin", "Tupalang basin locator", teal, ink),
        ("reg", "region", "Surkhandarya", "#F4DFB6", muted),
    ]:
        vector(k, src, label, fill(c, e, 0.21), group="Locators")
    for n in ("Cartographic masks", "Locators"):
        groups[n].setExpanded(False)
    return L


class SVG:
    """Layout drawing units are millimetres. SVG viewBox units are 0.01 mm."""

    """Unscaled map furniture, stored as a separate vector item for each QGIS map."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.s = [
            '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
            % (100 * w, 100 * h, 100 * w, 100 * h)
        ]

    def txt(self, x, y, t, pt=7.2, c=ink, a="middle", bold=False):
        pt = max(8.03, pt)
        self.s.append(
            '<text x="%.2f" y="%.2f" fill="%s" font-family="Arial" font-size="%d" font-weight="%s" text-anchor="%s">%s</text>'
            % (
                100 * x,
                100 * (y + 0.125 * pt),
                c,
                round(pt * 100 * 25.4 / 72),
                "bold" if bold else "normal",
                a,
                escape(str(t)),
            )
        )

    def line(self, x, y, xx, yy, c=muted, b=0.18, dash=False):
        b = max(b, 0.18)
        self.s.append(
            '<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="%.2f"%s/>'
            % (
                100 * x,
                100 * y,
                100 * xx,
                100 * yy,
                c,
                100 * b,
                ' stroke-dasharray="120 80"' if dash else "",
            )
        )

    def rect(self, x, y, w, h, c, edge="none", th=0.13):
        self.s.append(
            '<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="%s" stroke="%s" stroke-width="%.2f"/>'
            % (100 * x, 100 * y, 100 * w, 100 * h, c, edge, 100 * max(th, 0.18))
        )

    def polygon(self, points, c, edge="none", th=0.12):
        self.s.append(
            '<polygon points="%s" fill="%s" stroke="%s" stroke-width="%.2f"/>'
            % (
                " ".join("%.2f,%.2f" % (a * 100, b * 100) for a, b in points),
                c,
                edge,
                max(th, 0.18) * 100,
            )
        )

    def mark(self, x, y, typ, col, r=1):
        if typ in ("circle", "ring"):
            self.s.append(
                '<circle cx="%.2f" cy="%.2f" r="%.2f" fill="%s" stroke="%s" stroke-width="%.1f"/>'
                % (100 * x, 100 * y, 100 * r, col, ink, 23 if typ == "ring" else 18)
            )
        if typ == "triangle":
            self.polygon([(x, y - r * 1.15), (x - r, y + r * 0.85), (x + r, y + r * 0.85)], col)
        if typ == "square":
            self.rect(x - r, y - r, 2 * r, 2 * r, col)
        if typ == "diamond":
            self.polygon([(x, y - r), (x - r, y), (x, y + r), (x + r, y)], col)

    def title(self, code, title, pt=8.7):
        self.txt(0.7, 3.65, "(" + code[-1] + ")", 9.4, teal, "start", True)
        self.txt(6.8, 3.65, title, pt, ink, "start", True)

    def north(self, x, y):
        self.rect(x - 2.25, y - 1.68, 4.5, 10.7, WHITE)
        self.txt(x, y, "N", 7.35, ink, bold=True)
        self.polygon([(x, y + 2), (x - 1.58, y + 8.25), (x, y + 6.9), (x + 1.58, y + 8.25)], ink, ink)
        self.polygon([(x + 0.11, y + 2.92), (x + 0.11, y + 6.74), (x + 1.27, y + 7.8)], WHITE)

    def bar(self, x, y, metres, unit):
        w = metres / unit
        self.rect(x - 0.65, y - 3.9, w + 1.3, 5.45, WHITE)
        self.rect(x, y, w, 0.92, WHITE, ink, 0.18)
        self.rect(x, y, w / 2, 0.92, ink)
        self.txt(x + w / 2, y - 2.15, str(metres // 1000) + " km", 6.95)

    def ramp(self, k, x, y, w, vals=None):
        _, levels, cs, disc = spec[k]
        h = 2.85
        if disc:
            steps = len(cs)
            for j, c in enumerate(cs):
                self.rect(x + j * w / steps, y, w / steps + 0.025, h, c)
        else:
            grad = ['<defs><linearGradient id="ramp" x1="0%" x2="100%" y1="0%" y2="0%">']
            for v, c in zip(levels, cs):
                grad.append(
                    '<stop offset="%.6f" stop-color="%s"/>'
                    % ((v - levels[0]) / (levels[-1] - levels[0]), c)
                )
            self.s.extend(grad + ["</linearGradient></defs>"])
            self.rect(x, y, w, h, "url(#ramp)")
        self.rect(x, y, w, h, "none", muted, 0.12)
        for v in vals if vals is not None else levels:
            x0 = x + w * (
                levels.index(v) / (len(levels) - 1)
                if disc
                else (v - levels[0]) / (levels[-1] - levels[0])
            )
            self.line(x0, y + h, x0, y + h + 0.72, muted, 0.15)
            self.txt(x0, y + h + 2.85, "%g" % v, 7.05, ink)

    def save(self, path):
        path.write_text(
            "\n".join(self.s + ["</svg>"]).replace(
                'font-family="Arial"', 'font-family="' + escape(FONT) + '"'
            ),
            encoding="utf-8",
        )


# Chart panels are built from the study tables, as vector layout items.
# No R, pyplot, network, third party chart libraries or pre-rendered panels.
def draw_charts(root, assets):
    series = (blue, orange)
    channels = ("cal", "uncal")
    years = list(range(2001, 2025))

    def rows(name):
        return table(root, name)

    def one(data, **filters):
        matches = [
            r
            for r in data
            if all(
                (r[k] == a if isinstance(a, str) else float(r[k]) == a) for k, a in filters.items()
            )
        ]
        ensure(len(matches) == 1, "Expected one row for " + repr(filters))
        return matches[0]

    def scale(lo, hi, a, b):
        return lambda t: a + (t - lo) * (b - a) / (hi - lo)

    def start(code, title, w, h):
        g = SVG(w, h)
        g.title(code, title)
        return g

    def save(code):
        g.save(assets / ("Fig" + code + ".svg"))

    def hg(ticks, Y, l, r, bottom=None, top=None, positions=()):
        """Value axis at left, short outward ticks and a baseline. No background grid."""
        levels = list(ticks)
        y0 = Y(levels[0]) if bottom is None else bottom
        y1 = Y(levels[-1]) if top is None else top
        g.line(l, y1, l, y0, muted, 0.20)
        g.line(l, y0, r, y0, muted, 0.20)
        for v in levels:
            g.line(l - 0.87, Y(v), l, Y(v), muted, 0.20)
            g.txt(l - 1.48, Y(v), v, 8, muted, "end")
        for x in positions:
            g.line(x, y0, x, y0 + 0.83, muted, 0.20)

    def vg(ticks, X, top, bot):
        """Value axis at bottom with a clean origin line for the horizontal bars."""
        levels = list(ticks)
        g.line(X(0), top, X(0), bot, muted, 0.2)
        g.line(X(0), bot, X(levels[-1]), bot, muted, 0.2)
        for v in levels:
            g.line(X(v), bot, X(v), bot + 0.85, muted, 0.2)
            g.txt(X(v), bot + 3.36, v, 8, muted)

    def point(x, y, c, k, r=0.84, hollow=False):
        f = WHITE if hollow else c
        if k == 0:
            g.s.append(
                '<circle cx="%.3f" cy="%.3f" r="%.3f" fill="%s" stroke="%s" stroke-width="28"/>'
                % (100 * x, 100 * y, 100 * r, f, c)
            )
        elif k == 1:
            g.rect(x - r * 0.91, y - r * 0.91, 1.82 * r, 1.82 * r, f, c, 0.28)
        else:
            g.polygon([(x, y - 1.2 * r), (x - r, y + 0.8 * r), (x + r, y + 0.8 * r)], f, c, 0.20)

    def band(x, y, w, h, c, hatch=False):
        g.rect(x, y, w, h, c)
        if hatch:
            # Lines are clipped geometrically so Qt SVG needs no SVG pattern extension.
            s = 1.34
            while s < w + h - 0.15:
                a = max(0, s - h)
                b = min(s, w)
                if b - a > 0.21:
                    g.line(
                        x + a,
                        y + s - a,
                        x + b,
                        y + s - b,
                        "#854014" if c == "#F9E1BF" else WHITE,
                        0.18,
                    )
                s += 1.45

    def key(x, y, t, k=0, c=None, box=False, hatch=False):
        c = c or series[k]
        if box:
            band(x, y - 1.05, 3.75, 2.1, c, hatch)
        else:
            point(x + 1.5, y, c, k)
        g.txt(x + 5, y, t, 8, ink, "start")

    def legend(x, y=10.3, labs=("Adjusted", "Unadjusted"), colors=series, step=28, box=False):
        for k in range(2):
            key(x + k * step, y, labs[k], k, colors[k], box, box and k == 1)

    def trace(X, Y, vals, c, k, rad, open_all=False, open_first=False):
        for j in range(1, len(years)):
            g.line(X(years[j - 1]), Y(vals[j - 1]), X(years[j]), Y(vals[j]), c, 0.37, k != 0)
        for j, v in enumerate(vals):
            point(
                X(years[j]),
                Y(v),
                c,
                k,
                0.83 if open_first and not j else rad,
                open_all or (open_first and j == 0),
            )

    # 2c and 2d. Area-weighted series and sensitivity to event rules.
    annual = [r for r in rows("R16_annual") if r["rule"] == "baseline"]
    rules = rows("R16_sensitivity")
    ensure(len(annual) == 48 and len(rules) == 14, "Invalid IMERG tables")
    g = start("2c", "Annual basin mean R", 84, 65)
    legend(10)
    point(65, 10.3, muted, 0, 0.78, True)
    point(67.8, 10.3, muted, 1, 0.78, True)
    g.txt(70, 10.3, "2001", 8, muted, "start")
    X = scale(2001, 2024, 10.2, 79.5)
    Y = scale(0, 400, 53.8, 15)
    hg(
        range(0, 401, 100),
        Y,
        8.95,
        81,
        positions=[X(y) for y in (2001, 2006, 2011, 2016, 2020, 2024)],
    )
    for k, ch in enumerate(channels):
        vals = [float(one(annual, channel=ch, year=y)["R"]) for y in years]
        ensure(
            min(vals) >= 0
            and max(vals) <= 400
            and abs(sum(vals) / 24 - float(one(rules, channel=ch, rule="baseline")["R"])) < 1e-6,
            "IMERG annual mean",
        )
        trace(X, Y, vals, series[k], k, 0.59, open_first=True)
    for yr in (2001, 2006, 2011, 2016, 2020, 2024):
        g.txt(X(yr), 57.55, yr, 8, muted)
    g.txt(45, 62.45, "Year")
    save("2c")
    g = start("2d", "Event-rule sensitivity", 84, 65)
    legend(25)
    X = scale(0, 260, 22.5, 82)
    vg(range(0, 251, 50), X, 14.2, 53.8)
    for i, (r, label) in enumerate(
        [
            ("baseline", "Reference"),
            ("PLP25", "PLP ≥25%"),
            ("PLP75", "PLP ≥75%"),
            ("depth10", "Depth ≥10 mm"),
            ("depth15", "Depth ≥15 mm"),
            ("all_phase", "All phases"),
            ("no_cutoff", "No depth cut"),
        ]
    ):
        y = 16.5 + i * 5.87
        v = [float(one(rules, rule=r, channel=ch)["R"]) for ch in channels]
        ensure(0 <= min(v) <= max(v) <= 260, "Erosivity bounds")
        g.txt(20.6, y, label, 8, ink, "end", i == 0)
        g.line(X(v[0]), y, X(v[1]), y, "#8DA4AD", 0.5)
        for k in range(2):
            point(X(v[k]), y, series[k], k)
    g.txt(52, 62.45, "Mean annual R")
    save("2d")
    # 4a. Widths are the original percentages, without rescaling or rounding.
    exposure = [r for r in rows("exposure14D") if r["domain"] == "basin"]
    g = start("4a", "Erosivity by snow state", 84, 70)
    cols = ["#135471", "#76B7A5", "#F9E1BF"]
    for k, (x, t) in enumerate(zip([2, 22.7, 57.5], ["Snow", "Below threshold", "Unknown"])):
        key(x, 10.4, t, k, cols[k], True)
    X = scale(0, 100, 22.1, 81)
    vg(range(0, 101, 25), X, 14.4, 58.4)
    for i in range(6):
        w = (0, 5, 7)[i // 2]
        k = i % 2
        r = one(exposure, window=w, channel=channels[k])
        vals = [float(r[j]) for j in ("snow_pct", "below_pct", "unknown_pct")]
        ensure(min(vals) >= 0 and abs(sum(vals) - 100) < 1e-5, "Snow shares")
        y = 17.7 + i * 6.5 + (i // 2) * 2.1
        label = ("0" if not w else "±" + str(w)) + (" / adj." if not k else " / unadj.")
        g.txt(14.5, y, label, 8, ink, "end")
        if i < 2:
            g.txt(20.75, y, "%.1f" % vals[0], 8, blue, "end", True)
        for j, v in enumerate(vals):
            a = X(sum(vals[:j]))
            b = X(sum(vals[: j + 1]))
            g.rect(a, y - 2.4, b - a, 4.8, cols[j])
            if b - a > 8.2:
                g.txt((a + b) * 0.5, y, "%.1f" % v, 8, WHITE if j == 0 else ink)
    g.txt(51.55, 67.2, "Share of erosivity (%)")
    save("4a")
    # 4b. Hatch the second series as well as changing colour for greyscale printing.
    seasons = [r for r in rows("seasons14D") if r["domain"] == "basin"]
    g = start("4b", "Conditional snow recall", 84, 70)
    legend(18, 10.4, ("±5 days", "±7 days"), series, 30, True)
    Y = scale(0, 100, 58.4, 18)
    hg(range(0, 101, 25), Y, 9, 83)
    for i, ss in enumerate(["DJF", "MAM", "JJA", "SON"]):
        x = 18.3 + i * 18.3
        g.txt(x, 61.9, ss, 8, muted)
        for k, w in enumerate((5, 7)):
            v = float(one(seasons, season=ss, window=w)["snow_recall_pct"])
            ensure(0 <= v <= 100, "Recall bounds")
            u = x + (-3.95 if not k else 3.95)
            band(u - 3.18, Y(v), 6.36, Y(0) - Y(v), series[k], k == 1)
            g.rect(u - 3.62, Y(v) - 4.1, 7.24, 3.6, WHITE)
            g.txt(u, Y(v) - 2.32, "%.1f" % v, 8, series[k], bold=True)
    g.txt(46, 67.2, "Recall (%)")
    save("4b")
    # 4d. The two ends correspond to paired missing-cover and snow assumptions.
    summary = rows("summary14D")
    g = start("4d", "Modelled soil loss", 84, 103)
    legend(18, 10.7)
    X = scale(0, 130, 22, 82)
    vg(range(0, 121, 30), X, 20, 90)
    g.line(X(120), 90, X(130), 90, muted, 0.2)
    g.txt(1, 16.5, "Window (days) and snow protection", 8, muted, "start")
    for i, (w, level) in enumerate(
        [(0, "no"), (0, "half"), (5, "half"), (7, "half"), (0, "full"), (5, "full"), (7, "full")]
    ):
        y = 24.5 + i * 10.05
        label = (
            ("0" if not w else "±" + str(w)) + " / " + dict(no="0%", half="50%", full="100%")[level]
        )
        g.txt(20.2, y, label, 8, ink, "end", i == 3)
        for k, ch in enumerate(channels):
            r = one(summary, channel=ch, window=w)
            a, b = [float(r[level + v]) for v in ("_low", "_high")]
            ensure(0 <= a <= b <= 130, "Snow endpoints")
            yy = y + (-1.66 if k == 0 else 1.66)
            g.line(X(a), yy, X(b), yy, series[k], 0.42, k == 1)
            for v in (a, b):
                point(X(v), yy, series[k], k, 0.76)
    g.txt(52, 99.5, "Soil loss (t ha⁻¹ yr⁻¹)")
    save("4d")
    # 5d. Threshold × method, at fixed reference window and protection.
    allcases = rows("Joint16_scenarios")
    ensure(len(allcases) == 588, "Expected 588 primary configurations")
    a = [
        r
        for r in allcases
        if r["channel"] == "cal"
        and float(r["snow_window_days"]) == 7
        and float(r["alpha"]) == 0.5
        and r["method"] in ("area", "path")
    ]
    ensure(len(a) == 12, "Reference soil loss, 12 endpoints")
    g = start("5d", "Soil loss (t ha⁻¹ yr⁻¹)", 84, 48)
    legend(13, 10, ("Area LS", "Path LS"), series, 33)
    Y = scale(30, 110, 37.6, 14)
    hg((40, 70, 100), Y, 9, 82, bottom=Y(30), top=Y(107), positions=[21, 45, 69])
    for j, thr in enumerate([1, 0.5, 0.1]):
        x = 21 + 24 * j
        g.txt(x, 40.3, "%.1f" % thr, 8, muted)
        for k, method in enumerate(("area", "path")):
            lo, hi = [
                float(one(a, method=method, threshold_km2=thr, C_bound=z)["rate_t_ha_y"])
                for z in ("low", "high")
            ]
            ensure(30 < lo < hi < 110, "Loss endpoints")
            u = x + (-3.8 if not k else 3.8)
            g.line(u, Y(lo), u, Y(hi), series[k], 0.53)
            for v in (lo, hi):
                point(u, Y(v), series[k], k, 0.77)
    g.txt(45, 45.4, "Drainage threshold (km²)")
    save("5d")
    # 5e. Original 58 paired sites, not a subset selected after reranking.
    pairs = rows("paired15")
    g = start("5e", "Open-surface signal", 84, 48)
    colors = (teal, "#6A7E94")
    legend(13, 10.1, ("Priority", "Comparison"), colors, 31, True)
    Y = scale(0, 75, 37.8, 14.5)
    hg((0, 25, 50, 75), Y, 9.5, 82)
    for j, year in enumerate((2024, 2025)):
        cols = ("H_low_bsi", "C_low_bsi")
        s = [
            r
            for r in pairs
            if int(r["year"]) == year
            and float(r["common_months"]) >= 2
            and all(
                r[t].lower() not in ("", "nan", "na") and math.isfinite(float(r[t])) for t in cols
            )
        ]
        n = len(s)
        vals = [sum(int(float(r[t])) for r in s) for t in cols]
        ensure(
            n == len(set(r["pair"] for r in s))
            and n == (52, 57)[j]
            and vals == ([20, 22], [27, 32])[j],
            "Optical sample check",
        )
        x = 28 + j * 35
        g.txt(x, 41.1, "%d  (n = %d)" % (year, n), 8, muted)
        for k, v in enumerate(vals):
            y = Y(100 * v / n)
            u = x + (-5.6 if not k else 5.6)
            band(u - 4.9, y, 9.8, Y(0) - y, colors[k], bool(k))
            g.txt(u, y - 2.18, v, 8, ink, bold=True)
    g.txt(46, 45.8, "Pairs with signal (%)")
    save("5e")
    # 6a. Retention, counted only within the original 42.
    omit = rows("time_by_cap")
    g = start("6a", "Cells retained out of 42", 172, 58)
    X = scale(2001, 2024, 10, 167.65)
    Y = scale(19, 43, 46.8, 11)
    hg(
        (20, 25, 30, 35, 40, 42),
        Y,
        8.45,
        169,
        bottom=Y(20),
        top=Y(43),
        positions=[X(y) for y in range(2001, 2025)],
    )
    for year in (2001, 2004, 2007, 2010, 2013, 2016, 2019, 2022, 2024):
        g.txt(X(year), 49.2, year, 8, muted)
    retained = {}
    for j in (2, 0, 1):
        cap = (35, 50, 75)[j]
        clr = (orange, blue, "#526475")[j]
        kind = (2, 0, 1)[j]
        vals = [int(one(omit, cap_pct=cap, omitted_year=y)["retained_from_42"]) for y in years]
        ensure(19 <= min(vals) <= max(vals) <= 42 and len(omit) == 72, "Year omissions")
        retained[cap] = vals
        x = 64.7 + j * 36
        g.line(x, 3.65, x + 6, 3.65, clr, 0.40, j != 1)
        point(x + 3, 3.65, clr, kind, 0.78, j == 2)
        g.txt(x + 7.4, 3.65, "%d%% gradient limit" % cap, 8, ink, "start")
        trace(X, Y, vals, clr, kind, 0.72, open_all=j == 2)
    g.txt(89, 54.4, "Year omitted")
    save("6a")
    # 6c and 6d. Fixed post hoc area threshold and actual minima by rainfall map.
    sites = rows("sites45")
    original = rows("R_priority42")
    strict = sorted(r["id"] for r in original if int(r["joint4"]) == 1)
    rain = sorted(r["id"] for r in original if int(r["all_patterns"]) == 1)
    ids = rain + ["H417", "H151", "H482"]
    ensure(
        len(sites) == 45
        and len(original) == 42
        and strict == ["H128", "H177", "H219", "H347"]
        and rain == ["H148", "H162"]
        and {r["id"] for r in sites if int(r["minimum"]) >= 530} == set(ids),
        "Unexpected 45-site table",
    )
    area = [float(one(sites, id=s)["min_ha"]) for s in ids]
    ensure(sum(a >= 3.125 for a in area) == 4 and max(area) <= 6.25, "Half-cell eligibility")
    g = start("6c", "Minimum eligible area (ha)", 84, 63)
    X = scale(0, 7.3, 13.8, 82.8)
    vg([0, 1, 2, 3, 4, 5, 6.25], X, 12.6, 57)
    for j, (name, v) in enumerate(zip(ids, area)):
        y = 17.4 + j * 8.65
        col = orange if j < 2 else violet
        g.txt(11.8, y, name, 8, col, "end", True)
        g.rect(X(0), y - 2.38, X(v) - X(0), 4.76, col)
        g.txt(X(v) + 1.25, y, "%.2f" % v, 8, ink, "start")
    g.line(X(3.125), 12, X(3.125), 57, ink, 0.37, True)
    g.txt(X(3.125), 9.25, "3.125 ha", 8, ink, bold=True)
    save("6c")
    g = start("6d", "Minimum selections out of 588", 172, 52)
    pal = ["#E8EFF0", "#B3DFD6", "#57ACA5", "#07566A"]
    for k, (u, t) in enumerate(zip([83, 103, 128, 153], ["<530", "530–558", "559–587", "588"])):
        g.rect(u, 2.4, 4.3, 2.55, pal[k])
        g.txt(u + 5.65, 3.65, t, 8, ink, "start")
    labels = ["Original IMERG", "GloRESatE", "Published IMERG", "ERA5-Land", "CMORPH", "Minimum"]
    for j, site in enumerate(strict + ids):
        r = one(sites, id=site)
        vals = [
            int(r[k])
            for k in ["original", "GloRESatE", "IMERG_published", "ERA5Land", "CMORPH", "minimum"]
        ]
        ensure(0 <= min(vals[:5]) == vals[-1] and max(vals) <= 588, "Site minima " + site)
        x = 28 + j * 15.7 + (1.2 if j >= 4 else 0) + (1.2 if j >= 6 else 0)
        g.txt(x + 7.6, 10, site, 8, blue if j < 4 else orange if j < 6 else violet, bold=True)
        for i, v in enumerate(vals):
            y = 12.55 + i * 6.34 + (0.82 if i == 5 else 0)
            idx = sum(v >= q for q in (530, 559, 588))
            g.rect(x, y, 15.33, 5.99, pal[idx])
            g.txt(x + 7.65, y + 2.98, v, 8, WHITE if idx == 3 else ink, bold=i == 5)
            if j == 0:
                g.txt(26.4, y + 2.98, labels[i], 8, ink, "end", i == 5)
    save("6d")
    # S1. Complement of Fig. 6a at 50%. New entrants are deliberately excluded.
    lost = [42 - n for n in retained[50]]
    ensure(lost[years.index(2020)] == 12 == max(lost), "S1 check")
    g = SVG(172, 62)
    g.txt(0.8, 3.65, "Original cells no longer selected, out of 42", 8.85, ink, "start", True)
    g.txt(171, 3.65, "50% gradient limit", 8.05, muted, "end")
    Y = scale(0, 12, 44, 10)
    hg((0, 3, 6, 9, 12), Y, 7.05, 171)
    for j, (yr, v) in enumerate(zip(years, lost)):
        x = 10.7 + 6.82 * j
        col = orange if v == max(lost) else teal
        if v > 0:
            band(x - 2.42, Y(v), 4.84, Y(0) - Y(v), col, v == max(lost))
        g.txt(x, Y(v) - 2.32, v, 8, col if v else muted, bold=True)
        g.s.append(
            '<text transform="translate(%.1f,4650) rotate(-44)" text-anchor="end" font-family="Arial" font-size="283" fill="%s">%d</text>'
            % ((x + 0.34) * 100, muted, yr)
        )
    g.txt(89, 58.6, "Year omitted", 8.3)
    save("S1")


def place(q, i, x, y, w, h, name):
    q.addLayoutItem(i)
    i.setId(name)
    i.attemptResize(QgsLayoutSize(w, h))
    i.attemptMove(QgsLayoutPoint(x, y))
    return i


def picture(q, path, x, y, w, h, name):
    if not path.is_file():
        raise FileNotFoundError(path)
    img = QgsLayoutItemPicture(q)
    img.setPicturePath(str(path))
    place(q, img, x, y, w, h, name)
    if img.isMissingImage():
        raise ValueError("Cannot load " + str(path))


def mapitem(q, code, ls, x, y, w, h, mid, unit, crs=32642):
    m = place(q, QgsLayoutItemMap(q), x, y, w, h, "MAP " + code)
    m.setCrs(QgsCoordinateReferenceSystem("EPSG:" + str(crs)))
    m.setLayers(ls)
    m.setKeepLayerSet(True)
    m.setFrameEnabled(False)
    x0, y0 = mid
    m.setExtent(
        QgsRectangle(x0 - w * unit / 2, y0 - h * unit / 2, x0 + w * unit / 2, y0 + h * unit / 2)
    )
    return m


def create(root, target):
    # The two small GeoPackages can still be open in the active project.
    # A consistent SQLite snapshot lets a new project use its own vector files.
    root = Path(root).resolve()
    target = Path(target).resolve()
    ensure(
        target.parent == root and target.suffix.lower() == ".qgz",
        "Yangi loyiha papkasini tekshiring.",
    )
    if target.exists():
        raise FileExistsError(target)
    maps = root / "data/maps"
    if target.name != "Tupalang.qgz":
        import sqlite3
        from contextlib import closing

        base = root / ("graphics_" + target.stem)
        base.mkdir(exist_ok=False)
        vectors = base / "vectors"
        vectors.mkdir()
        for src in ("study.gpkg", "drainage.gpkg"):
            uri = (maps / src).as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True, timeout=5.0)) as source:
                with closing(sqlite3.connect(str(vectors / src))) as dest:
                    source.backup(dest)
                    ensure(dest.execute("PRAGMA quick_check").fetchone()[0] == "ok", src)
    else:
        vectors = maps
    # Keep the SQLite journal setting local to this build and this thread.
    try:
        from osgeo import gdal

        setter = getattr(gdal, "SetThreadLocalConfigOption", None)
        getter = getattr(gdal, "GetThreadLocalConfigOption", None)
    except ImportError:
        setter = getter = None
    if not setter or not getter:
        return build_project(root, target, vectors)
    old = getter("OGR_SQLITE_JOURNAL")
    setter("OGR_SQLITE_JOURNAL", "DELETE")
    try:
        return build_project(root, target, vectors)
    finally:
        setter("OGR_SQLITE_JOURNAL", old)


def build_project(root, target, vectors):
    """Assemble 19 live map frames, 11 CSV charts and their cartographic keys."""
    root = Path(root).resolve()
    target = Path(target).resolve()
    assets = root / ("graphics" if target.name == "Tupalang.qgz" else "graphics_" + target.stem)
    if target.exists():
        raise FileExistsError(target)
    assets.mkdir(exist_ok=True)
    draw_charts(root, assets)
    P = QgsProject()
    P.setFileName(str(target))
    P.setFilePathStorage(Qgis.FilePathType.Relative)
    md = P.metadata()
    md.setTitle("Tupalang | Hillslope survey priorities, 2001–2024")
    P.setMetadata(md)
    P.setCrs(QgsCoordinateReferenceSystem("EPSG:32642"))
    L = layers(P, root, vectors)
    with (root / "data/tables/sites45.csv").open(encoding="utf-8-sig") as f:
        coords = {row["id"]: (float(row["E_m"]), float(row["N_m"])) for row in csv.DictReader(f)}

    def page(num, name, H):
        q = QgsPrintLayout(P)
        q.initializeDefaults()
        q.setName("Fig%s   %s" % (num, name))
        q.pageCollection().pages()[0].setPageSize(QgsLayoutSize(172, H))
        q.renderContext().setDpi(600)
        if hasattr(Qgis, "LayoutRenderFlag"):
            q.renderContext().setFlag(Qgis.LayoutRenderFlag.LosslessImageRendering, True)
        else:
            q.renderContext().setFlag(QgsLayoutRenderContext.FlagLosslessImageRendering, True)
        q.setCustomProperty("pdfLosslessImageCompression", True)
        if not P.layoutManager().addLayout(q):
            raise RuntimeError(name)
        return q

    def art(s, code, x, y):
        path = assets / ("Map_" + code + ".svg")
        s.save(path)
        picture(q, path, x, y, s.w, s.h, "KEY " + code)

    def plot(code, x, y, w, h):
        picture(q, assets / ("Fig" + code + ".svg"), x, y, w, h, "CHART " + code)

    def locator(code, name, x, w, keys, mid, u, zone):
        s = SVG(w, 65)
        s.title(code, name)
        left = 9 if code == "1a" else 12.8
        right = w - 1.4
        top = 7.2
        height = 52
        mw = right - left
        m = mapitem(q, code, [L[n] for n in keys], x + left, top, mw, height, mid, u, zone)
        graticule(m, code)
        s.rect(left, top, mw, height, "none", "#80979E", 0.18)

        def markxy(e, n):
            return left + mw / 2 + (e - mid[0]) / u, top + height / 2 - (n - mid[1]) / u

        if code == "1a":
            s.bar(left + 3.1, 55.2, 300000, u)
            s.north(right - 4.6, 11.4)
            s.rect(left + mw * 0.43 - 11.5, 26.8, 23, 4.4, "#E5ECEC")
            s.txt(left + mw * 0.43, 29, "UZBEKISTAN", 8.45, "#344E59", bold=True)
            px, py = markxy(875000, 4216000)
            s.line(px, py, 77.5, 49.7, ink, 0.22)
            s.rect(77.9, 47.55, 20.6, 4.3, WHITE)
            s.txt(78.35, 49.7, "Surkhandarya", 8.05, ink, "start")
        else:
            s.bar(left + 1.5, 57.0, 50000, u)
            s.north(left + 4.7, 13.3)
            px, py = markxy(401000, 4299500)
            s.line(px, py, 34.8, 15.5, ink, 0.22)
            s.rect(20.2, 13.6, 14.1, 7.45, WHITE)
            s.txt(33.8, 15.6, "Tupalang", 8.05, teal, "end", True)
            s.txt(33.8, 19.0, "basin", 8.05, teal, "end", True)
        art(s, code, x, 0)

    def thematic(code, title, x, y, w, h, mh, keys, k=None, vals=None, unit_label="", sites=False):
        s = SVG(w, h)
        s.title(code, title, 8.35 if w < 60 else 8.7)
        geo = code in ("1c", "1d")
        left = 12.5 if geo else 9.9
        right = w - (3.8 if geo else 1.6)
        top = 7.15
        bot = top + mh
        mw = right - left
        unit = 92400 / mh
        cx = 399800
        cy = 4278250
        if geo:
            cx, cy = 400850, 4277550
        x0 = cx - unit * mw / 2
        y0 = cy + unit * mh / 2

        def A(e):
            return left + (e - x0) / unit

        def B(n):
            return top + (y0 - n) / unit

        m = mapitem(q, code, [L[a] for a in keys], x + left, y + top, mw, mh, (cx, cy), unit)
        s.rect(left, top, mw, mh, "none", "#869CA3", 0.16)
        if geo:
            graticule(m, code)
        else:
            for v in [4240, 4260, 4280, 4300, 4320]:
                b = B(v * 1000)
                s.line(left - 0.85, b, left, b)
                s.txt(left - 1.43, b, str(v), 6.85, muted, "end")
            for v in [380, 400, 420] if w < 60 else [370, 390, 410, 430]:
                a = A(v * 1000)
                s.line(a, bot, a, bot + 0.84)
                s.txt(a, bot + 2.99, v, 6.95, muted)
            if code in ["1c", "1d", "2a", "2b"]:
                s.txt(right - 1.8, bot - 3.6, "UTM 42N (km)", 6.9, muted, "end")
        s.north(
            right - 5.7 if code == "6b" else left + (6.9 if geo else 4.6),
            top + mh * (0.526 if geo else 0.615),
        )
        s.bar(left + 3.4, bot - 3.65, 20000 if w >= 60 else 10000, unit)
        if k:
            bx = left + 0.4 if w >= 60 else 5.4
            bw = right - bx - (2.3 if w >= 60 else 2.9)
            s.ramp(k, bx, bot + 6.52, bw, vals)
            if unit_label:
                s.txt(bx + bw / 2, bot + 16.6, unit_label, 7.25)
        if code == "1c":
            s.txt(right - 4.9, bot - 5.0, "WGS 84", 8, muted, "end")
            s.line(9.5, h - 2.9, 15.6, h - 2.9, "#004C7D", 0.42)
            s.txt(17, h - 2.9, "Drainage, upstream area ≥10 km²", 7.25, ink, "start")
        if code == "1d":
            s.txt(right - 4.9, bot - 5.0, "WGS 84", 8, muted, "end")
            s.rect(6, h - 4.16, 4.1, 2.55, WHITE, muted, 0.18)
            s.line(8.05, h - 4.1, 8.05, h - 1.65, muted, 0.18)
            s.line(6, h - 2.88, 10.1, h - 2.88, muted, 0.18)
            s.txt(11.6, h - 2.9, "IMERG 0.1° grid", 7.2, ink, "start")
            s.rect(38, h - 4.15, 4.1, 2.5, gray, muted, 0.15)
            s.txt(44, h - 2.9, "No model value", 7.2, ink, "start")
        if code == "4c":
            s.rect(9.8, h - 3.6, 4.1, 2.45, gray, muted, 0.13)
            s.txt(15.7, h - 2.4, "No model value", 7.05, ink, "start")
            s.txt(81.7, h - 2.4, "UTM 42N (km)", 7.05, muted, "end")
        if code == "5c":
            # One compact group of 11 centres includes four of the 12 pilot sites.
            # These are the same coordinates, shown again in a 4 km x 4.5 km detail.
            ix, iy, iw, ih = 60.65, 45.55, 20, 22.5
            u = 200.0
            mid = (413250, 4300250)
            detail = mapitem(
                q,
                "5c detail",
                [L[k] for k in ("pilot_in", "robust_in", "sensitive_in", "outline", "sitesbg")],
                x + ix,
                y + iy,
                iw,
                ih,
                mid,
                u,
            )
            detail.setBackgroundEnabled(True)
            s.rect(ix, iy, iw, ih, "none", muted, 0.24)
            ax, ay = A(mid[0]), B(mid[1])
            # A thin white surround keeps the locator legible on dense symbols.
            ww, hh = 4000 / unit + 2.7, 4500 / unit + 2.7
            for col, th in [(WHITE, 0.56), (ink, 0.20)]:
                s.rect(ax - ww / 2, ay - hh / 2, ww, hh, "none", col, th)
            s.line(ax + ww / 2, ay + hh / 2, ix + 1.15, iy, muted, 0.22)
            s.rect(ix + 1.85, iy + ih - 2.75, 1000 / u, 0.75, WHITE, ink, 0.18)
            s.rect(ix + 1.85, iy + ih - 2.75, 500 / u, 0.75, ink)
            s.txt(ix + 8.05, iy + ih - 2.38, "1 km", 8, ink, "start")
            for j, (kind, c, n) in enumerate(
                [
                    ("circle", teal, "All 588 (42)"),
                    ("diamond", orange, "Sensitive (16)"),
                    ("ring", "none", "Pilot sites (12)"),
                ]
            ):
                xx = [3, 28.5, 56.5][j]
                s.mark(xx, h - 8.7, kind, c, 1.08)
                s.txt(xx + 2.5, h - 8.7, n, 7.0, ink, "start")
            s.rect(1.3, h - 4.0, 4.25, 2.45, gray, muted, 0.13)
            s.txt(7.1, h - 2.8, "No model value in (a, b)", 7.0, ink, "start")
            s.txt(82, h - 2.8, "UTM 42N (km)", 7.0, muted, "end")
        if code == "6b":
            # Two centres only 0.76 mm apart in the overview. Keep their actual
            # UTM positions and show both in a second, live QGIS map at 1:100,000.
            pair = ("H148", "H162")
            ei, ni = [sum(coords[p][j] for p in pair) / 2 for j in (0, 1)]
            u = 100.0
            ix, iy, iw, ih = 11.5, 53.8, 20.5, 21.15
            centre = (ei, ni - 140.0)
            detail = mapitem(
                q, "6b detail", [L["orig90"], L["sitesbg"]], x + ix, y + iy, iw, ih, centre, u
            )
            detail.setBackgroundEnabled(True)
            s.rect(ix, iy, iw, ih, "none", muted, 0.24)
            ax, ay = A(ei), B(ni)
            s.mark(ax, ay, "ring", "none", 1.8)
            s.line(ax - 0.46, ay + 1.77, ix + iw - 1.65, iy, muted, 0.21)
            for site, offset, anchor in [("H148", 1.55, "start"), ("H162", -1.55, "end")]:
                e, n = coords[site]
                xx = ix + iw / 2 + (e - centre[0]) / u
                yy = iy + ih / 2 - (n - centre[1]) / u
                s.txt(xx + offset, yy, site, 8.05, "#823909", anchor, True)
            # The detail has a separate 500 m bar, measured in projected units.
            s.rect(ix + 1.75, iy + ih - 2.95, 500 / u, 0.73, WHITE, ink, 0.18)
            s.rect(ix + 1.75, iy + ih - 2.95, 250 / u, 0.73, ink)
            s.txt(ix + 8.05, iy + ih - 2.6, "500 m", 8, ink, "start")
            for site, dx, dy in [
                ("H151", 6, -5.4),
                ("H417", 10.5, 6.5),
                ("H482", 4.35, 5.55),
            ]:
                e, n = coords[site]
                a = A(e)
                b = B(n)
                xb = a + dx
                yb = b + dy
                d = math.hypot(dx, dy)
                side = 1 if dx > 0 else -1
                s.line(a + dx * 0.91 / d, b + dy * 0.91 / d, xb, yb, ink, 0.21)
                s.rect(xb + (0.2 if dx > 0 else -8.9), yb - 1.68, 8.7, 3.36, WHITE)
                s.txt(
                    xb + side * 0.65,
                    yb,
                    site,
                    7.3,
                    orange if site in ("H148", "H162") else violet,
                    "start" if dx > 0 else "end",
                    True,
                )
            s.txt(
                (left + right) / 2,
                h - 2.45,
                "UTM zone 42N  ·  easting and northing (km)",
                7.05,
                muted,
            )
        art(s, code, x, y)

    def raster(k):
        return ["outline", "clip", k, "empty"]

    def commonbar(code, k, txt):
        s = SVG(172, 11)
        s.txt(1, 4.6, txt, 7.75, ink, "start", True)
        s.ramp(k, 45.5, 1.3, 121)
        s.line(1, 10.5, 171, 10.5, "#B2C2C5", 0.18)
        art(s, code, 0, 90 if k == "cal" else 91)

    q = page(1, "Study area", 183)
    locator("1a", "Uzbekistan", 0, 101, ["loc", "su", "uz"], (635000, 4590000), 20100, 32641)
    locator("1b", "Surkhandarya", 104, 68, ["locb", "reg"], (370000, 4218500), 4410, 32642)
    thematic(
        "1c",
        "Elevation (m) and drainage",
        0,
        68,
        84,
        115,
        85,
        ["outline", "clip", "drain", "elevation"],
        "elevation",
        [400, 1500, 2500, 3500, 4600],
    )
    thematic(
        "1d",
        "Mean eligible area (ha per cell)",
        88,
        68,
        84,
        115,
        85,
        ["outline", "clip", "grid", "area_ha", "empty"],
        "area_ha",
    )
    q = page(2, "Rainfall erosivity", 167)
    for j, k in enumerate(["cal", "uncal"]):
        thematic(
            "2" + "ab"[j],
            ["Gauge-adjusted IMERG", "Unadjusted IMERG"][j],
            88 * j,
            0,
            84,
            89,
            77.3,
            ["outline", k],
        )
    commonbar("2_key", "cal", "R (MJ mm ha⁻¹ h⁻¹ yr⁻¹)")
    plot("2c", 0, 102, 84, 65)
    plot("2d", 88, 102, 84, 65)
    q = page(3, "Soil and terrain", 180)
    for i, (k, title, vals) in enumerate(
        [
            ("sand", "Sand (%)", [10, 25, 40, 60]),
            ("silt", "Silt (%)", [10, 25, 40, 60]),
            ("soc", "Organic carbon (%)", None),
            ("K", "Soil erodibility K", [0.029, 0.034, 0.039, 0.044]),
            ("ls_area", "Area-based LS", None),
            ("ls_path", "Path-based LS", None),
        ]
    ):
        thematic(
            "3" + "abcdef"[i], title, 58 * (i % 3), 86 * (i // 3), 56, 85, 62.5, raster(k), k, vals
        )
    key = SVG(172, 8)
    key.line(1, 0.35, 171, 0.35, "#B2C2C5")
    key.rect(1.1, 3.15, 4, 2.45, gray, muted, 0.14)
    key.txt(6.5, 4.4, "No estimate", 7.05, ink, "start")
    key.txt(38, 4.4, "K in t ha h (ha MJ mm)⁻¹", 7.05, ink, "start")
    key.txt(78, 4.4, "LS is dimensionless", 7.05, ink, "start")
    key.txt(171, 4.4, "Easting and northing, UTM 42N (km)", 7.05, muted, "end")
    art(key, "3_key", 0, 172)
    q = page(4, "Snow and exposure", 176)
    plot("4a", 0, 0, 84, 70)
    plot("4b", 88, 0, 84, 70)
    thematic(
        "4c",
        "Unknown share of adjusted R, ±7 days (%)",
        0,
        73,
        84,
        103,
        74.5,
        raster("unknown_R"),
        "unknown_R",
        [0, 15, 30, 45, 65],
    )
    plot("4d", 88, 73, 84, 103)
    q = page(5, "Soil loss and field priorities", 201)
    for j, k in enumerate(["rate_low", "rate_high"]):
        thematic(
            "5" + "ab"[j],
            ["Lower reference endpoint", "Upper reference endpoint"][j],
            88 * j,
            0,
            84,
            90,
            78.2,
            raster(k),
        )
    commonbar("5_key", "rate_low", "Soil loss (t ha⁻¹ yr⁻¹)")
    thematic(
        "5c",
        "Original priority screen",
        0,
        103,
        84,
        98,
        72.8,
        ["pilot", "robust", "sensitive", "outline", "sitesbg"],
    )
    plot("5d", 88, 103, 84, 48)
    plot("5e", 88, 153, 84, 48)
    q = page(6, "Site selection sensitivity", 211)
    plot("6a", 0, 0, 172, 58)
    thematic(
        "6b",
        "Priority cells",
        0,
        61,
        84,
        96,
        77.6,
        ["orig90", "new90", "strict", "other", "outline", "sitesbg"],
    )
    key = SVG(84, 29)
    for j, (kind, c, sz, name) in enumerate(
        [
            ("circle", "#A9B9BF", 0.73, "Other original cells (36)"),
            ("triangle", blue, 1.13, "All years and gradients, original rainfall (4)"),
            ("diamond", orange, 1.25, "≥90% in every test, from the original 42 (2)"),
            ("square", violet, 1, "≥90% in every test, outside the 42 (3)"),
        ]
    ):
        yy = 4.25 + j * 6.2
        key.mark(2.4, yy, kind, c, sz)
        key.txt(6, yy, name, 7.65, ink, "start")
    key.line(1, 27.7, 83, 27.7, "#B2C2C5")
    art(key, "6_key", 88, 61)
    plot("6c", 88, 92, 84, 63)
    plot("6d", 0, 159, 172, 52)
    q = page("S1", "Year omissions", 62)
    plot("S1", 0, 0, 172, 62)
    ext = QgsRectangle(L["outline"].extent())
    ext.scale(1.12)
    P.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(ext, P.crs()))
    if not P.write():
        raise RuntimeError(P.error())
    # Keep fallback layout layer sources portable even on QGIS builds serialising
    # these secondary references as absolute paths. Layer IDs are unchanged.
    tmp = target.with_suffix(".tmp")
    with ZipFile(target) as src, ZipFile(tmp, "w") as dst:
        for f in src.infolist():
            b = src.read(f)
            if f.filename.endswith(".qgs"):
                for prefix in {str(root) + os.sep, root.as_posix() + "/"}:
                    b = b.replace(prefix.encode(), b"./")
            dst.writestr(f, b)
    os.replace(tmp, target)
    print("Saved", target)
    return P


# -------------------- Output, independent of the dialog --------------------
def validate_layout(q, key):
    ensure(isinstance(q, QgsPrintLayout), key + " maketi topilmadi.")
    q.refresh()
    maps = 0
    pictures = 0
    for part in q.items():
        if isinstance(part, QgsLayoutItemPicture):
            pictures += 1
            part.refreshPicture()
            ensure(not part.isMissingImage(), "SVG topilmadi: " + part.picturePath())
        elif isinstance(part, QgsLayoutItemMap):
            maps += 1
            ensure(
                part.layers() and all(t.isValid() for t in part.layers()),
                key + " | Qatlam manbasini tekshiring.",
            )
            if key == "Fig1":
                grids = part.grids().asList()
                ensure(
                    any(g.enabled() and g.crs().authid() == "EPSG:4326" for g in grids),
                    part.id() + " | WGS 84 daraja to‘ri o‘chirilgan.",
                )
    ensure(
        maps == dict(zip(NAMES, (4, 2, 6, 1, 4, 2, 0)))[key] and pictures > 0,
        key + " | Maket to‘liq emas. Asl Tupalang.qgz faylini oching.",
    )


def cmyk_tiff(png, dst, profile, dpi):
    # Use the supplied press profile. Only this optional conversion needs Pillow.
    from PIL import Image, ImageCms

    with Image.open(str(png)) as im:
        if "A" in im.getbands():
            white = Image.new("RGB", im.size, "white")
            white.paste(im, mask=im.getchannel("A"))
        else:
            white = im.convert("RGB")
    data = Path(profile).read_bytes()
    out = ImageCms.profileToProfile(
        white,
        ImageCms.createProfile("sRGB"),
        ImageCms.ImageCmsProfile(io.BytesIO(data)),
        outputMode="CMYK",
    )
    out.save(str(dst), format="TIFF", compression="tiff_lzw", dpi=(dpi, dpi), icc_profile=data)
    out.close()
    white.close()


def export_figures(
    project, folder, keys=NAMES, dpi=600, formats=("PNG", "PDF"), progress=None, icc_path=None
):
    """Write one file per figure/format. Never overwrite an existing output."""
    folder = Path(folder)
    keys = tuple(keys)
    formats = tuple(formats)
    ensure(keys and set(keys) <= set(NAMES), "Fig1–Fig6 yoki FigS1 ni tanlang.")
    ensure(formats and set(formats) <= set(("PNG", "PDF", "TIFF")), "Formatni tekshiring.")
    ensure(dpi in (150, 300, 600), "150, 300 yoki 600 dpi ni tanlang.")
    if "TIFF" in formats:
        ensure(
            "PNG" in formats and icc_path and Path(icc_path).is_file(),
            "CMYK uchun PNG va chop etish ICC fayli kerak.",
        )
        from PIL import ImageCms

        prof = ImageCms.ImageCmsProfile(io.BytesIO(Path(icc_path).read_bytes()))
        ensure(prof.profile.xcolor_space.strip() == "CMYK", "CMYK turidagi ICC faylini tanlang.")
    folder.mkdir(parents=True, exist_ok=True)
    layouts = {q.name().split()[0]: q for q in project.layoutManager().layouts() if q.name().strip()}
    for k in keys:
        for f in formats:
            dest = folder / (k + (".tif" if f == "TIFF" else "." + f.lower()))
            ensure(not dest.exists(), "Fayl allaqachon mavjud: " + str(dest))
    written = []
    for i, key in enumerate(keys):
        if progress and not progress(i, len(keys), key):
            break
        q = layouts.get(key)
        validate_layout(q, key)
        ex = QgsLayoutExporter(q)
        if "PNG" in formats:
            png = folder / (key + ".png")
            img = ex.renderPageToImage(0, dpi=dpi)
            ensure(not img.isNull(), key + " | Xotira yetishmadi. 300 dpi ni sinang.")
            img.setDotsPerMeterX(round(dpi / 0.0254))
            img.setDotsPerMeterY(round(dpi / 0.0254))
            ensure(img.save(str(png), "PNG"), str(png) + " saqlanmadi.")
            del img
            written.append(png)
        if "PDF" in formats:
            pdf = folder / (key + ".pdf")
            cfg = QgsLayoutExporter.PdfExportSettings()
            cfg.dpi = dpi
            # Preserve class boundaries and the original raster colours in PDF.
            # QGIS 4 moved the flags into Qgis.LayoutRenderFlag.
            if hasattr(Qgis, "LayoutRenderFlag"):
                lossless = Qgis.LayoutRenderFlag.LosslessImageRendering
            else:
                lossless = QgsLayoutRenderContext.FlagLosslessImageRendering
            cfg.flags = cfg.flags | lossless
            cfg.simplifyGeometries = False
            cfg.exportMetadata = False
            cfg.rasterizeWholeImage = False
            if hasattr(Qgis, "TextRenderFormat"):
                cfg.textRenderFormat = Qgis.TextRenderFormat.AlwaysOutlines
            status = ex.exportToPdf(str(pdf), cfg)
            if getattr(status, "value", status) != 0:
                raise RuntimeError(
                    str(pdf)
                    + " | PDF "
                    + str(status)
                    + " "
                    + str(getattr(ex, "errorMessage", lambda: "")())
                )
            written.append(pdf)
        if "TIFF" in formats:
            tif = folder / (key + ".tif")
            cmyk_tiff(png, tif, icc_path, dpi)
            written.append(tif)
        del ex
        gc.collect()
        print(key, " | ", dpi, "dpi | ", " + ".join(formats))
    return written


# -------------------- Desktop menu (QGIS 3 / Qt5 and QGIS 4 / Qt6) --------------------
def project_folder(parent):
    """Locate the data without relying on the process working directory."""
    # The editor may call exec(compile(...)) without setting __file__.
    candidates = [
        inspect.currentframe().f_code.co_filename,
        QgsProject.instance().absoluteFilePath(),
        globals().get("__file__", ""),
    ]

    def ready(r):
        return (r / "data/maps/study.gpkg").is_file() and (
            r / "data/tables/time_by_cap.csv"
        ).is_file()

    for f in candidates:
        if f and not str(f).startswith("<"):
            folder = Path(f).resolve().parent
            if ready(folder):
                return folder
    f, _ = QFileDialog.getOpenFileName(
        parent,
        "ZIP ochilgan papkadan Tupalang.qgz yoki TUPALANG.py ni tanlang",
        str(Path.home()),
        "To‘palang (*.qgz *.py)",
    )
    if not f:
        return None
    folder = Path(f).resolve().parent
    ensure(
        ready(folder),
        "Avval ZIP ichidagi barcha fayllarni bitta papkaga chiqaring. data papkasi kerak.",
    )
    return folder


def menu(parent, root):
    dlg = QDialog(parent)
    dlg.setWindowTitle("To‘palang  |  QGIS  ·  v2")
    dlg.setMinimumWidth(425)
    body = QVBoxLayout(dlg)
    body.setSpacing(9)
    title = QLabel("<b>To‘palang daryosi havzasi</b>  ·  2001–2024")
    body.addWidget(title)

    def choice(label, items):
        body.addWidget(QLabel(label))
        box = QComboBox()
        box.addItems(list(items))
        body.addWidget(box)
        return box

    fig = choice("Rasm", [k + "   " + t for k, t in zip(NAMES, TITLES)] + ["Hammasi  ·  1–6 va S1"])
    res = choice(
        "Sifat", ("150 dpi  ·  Tezkor ko‘rish", "300 dpi  ·  Tekshirish", "600 dpi  ·  Nashr uchun")
    )
    typ = choice(
        "Format", ("PNG + PDF", "PNG", "PDF", "PNG + PDF + CMYK TIFF  (ICC va Pillow kerak)")
    )
    rebuild = QCheckBox("Qayta qurish  ·  CSV va GIS qatlamlaridan yangi .qgz yaratish")
    body.addWidget(rebuild)
    tip = QLabel("Eksportlar loyiha ichidagi exports papkasiga yoziladi.")
    tip.setWordWrap(True)
    body.addWidget(tip)
    controls = QHBoxLayout()
    cancel = QPushButton("Bekor qilish")
    go = QPushButton("Eksport")
    go.setDefault(True)
    controls.addStretch(1)
    controls.addWidget(cancel)
    controls.addWidget(go)
    body.addLayout(controls)

    def toggle(flag):
        for b in (fig, res, typ):
            b.setEnabled(not flag)
        go.setText("Qayta qurish" if flag else "Eksport")
        tip.setText(
            "Asl loyiha saqlanadi. Yangi .qgz faylini alohida oching."
            if flag
            else "Eksportlar loyiha ichidagi exports papkasiga yoziladi."
        )

    rebuild.toggled.connect(toggle)
    cancel.clicked.connect(dlg.reject)
    go.clicked.connect(dlg.accept)
    if not (root / "Tupalang.qgz").is_file():
        rebuild.setChecked(True)
    dialog_exec = getattr(dlg, "exec", None) or dlg.exec_
    if not dialog_exec():
        return None
    n = fig.currentIndex()
    keys = (NAMES[n],) if n < len(NAMES) else NAMES
    fmt = (("PNG", "PDF"), ("PNG",), ("PDF",), ("PNG", "PDF", "TIFF"))[typ.currentIndex()]
    return (rebuild.isChecked(), keys, (150, 300, 600)[res.currentIndex()], fmt)


def desktop():
    from qgis.utils import iface as qiface

    parent = qiface.mainWindow() if qiface else None
    title = "To‘palang  |  QGIS  ·  v2"
    bar = None
    try:
        root = project_folder(parent)
        if root is None:
            return
        config = menu(parent, root)
        if not config:
            return
        rebuild, keys, dpi, formats = config
        if rebuild:
            output = root / ("Tupalang_" + stamp() + ".qgz")
            other = create(root, output)
            del other
            QMessageBox.information(
                parent, title, "Yangi loyihani QGIS orqali oching.\n" + str(output)
            )
            return
        profile = None
        if "TIFF" in formats:
            try:
                from PIL import ImageCms  # noqa: F401
            except ImportError:
                QMessageBox.warning(
                    parent,
                    title,
                    "QGIS Python muhitida Pillow/ImageCms topilmadi. PNG + PDF ni tanlang.",
                )
                return
            profile, _ = QFileDialog.getOpenFileName(
                parent, "CMYK chiqish profilini tanlang", str(root), "ICC (*.icc *.icm *.ICC *.ICM)"
            )
            if not profile:
                return
        active = QgsProject.instance()
        path = active.absoluteFilePath()
        if (
            path
            and Path(path).resolve().parent == root
            and set(NAMES)
            <= {q.name().split()[0] for q in active.layoutManager().layouts() if q.name().strip()}
        ):
            project = active
        else:
            project = QgsProject()
            ensure(
                project.read(str(root / "Tupalang.qgz")),
                "Tupalang.qgz ochilmadi. Qayta qurishni tanlang.",
            )
        output = root / "exports" / (stamp() + "_" + str(dpi) + "dpi")
        bar = QProgressDialog(
            "Eksport boshlanmoqda…", "Keyingi rasmni bekor qilish", 0, len(keys), parent
        )
        bar.setWindowTitle(title)
        bar.setMinimumDuration(0)
        bar.setModal(True)
        bar.setAutoClose(False)
        bar.setMinimumWidth(400)

        def tick(index, total, key):
            if bar.wasCanceled():
                return False
            bar.setLabelText("%s  ·  %d / %d  ·  %d dpi" % (key, index + 1, total, dpi))
            bar.setValue(index)
            QApplication.processEvents()
            return not bar.wasCanceled()

        written = export_figures(project, output, keys, dpi, formats, tick, profile)
        bar.close()
        title_line = (
            "Eksport tugadi" if len(written) == len(keys) * len(formats) else "Eksport to‘xtatildi"
        )
        print(title_line, str(output))
        QMessageBox.information(
            parent, title, "%s. %d ta fayl.\n%s" % (title_line, len(written), output)
        )
        if written:
            from qgis.PyQt.QtCore import QUrl
            from qgis.PyQt.QtGui import QDesktopServices

            QDesktopServices.openUrl(QUrl.fromLocalFile(str(output)))
    except Exception as exc:
        if bar is not None:
            bar.close()
        traceback.print_exc()
        QMessageBox.critical(
            parent,
            title,
            "Amal yakunlanmadi.\n" + str(exc) + "\n\nBatafsil xabar Python Console oynasida.",
        )
    finally:
        if bar is not None:
            bar.deleteLater()


if __name__ in ("__main__", "__console__", "console") or "iface" in globals():
    desktop()
