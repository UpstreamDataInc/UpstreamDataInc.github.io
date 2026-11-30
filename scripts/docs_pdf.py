"""Shared Markdown and ReportLab utilities for generated documentation PDFs."""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass, field
from functools import lru_cache
from html.entities import name2codepoint
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

import markdown
import zensical
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Table, TableStyle
from svglib.svglib import svg2rlg

ROOT = Path(__file__).parent.parent
ICON_DIRECTORY = Path(zensical.__file__).parent / "templates" / ".icons" / "lucide"
ICON_VERTICAL_OFFSET = 2
STATIC_CHECKBOXES_START = "<!-- pdf-checkboxes: static -->"
FILLABLE_CHECKBOXES_START = "<!-- pdf-checkboxes: fillable -->"
CHECKBOXES_END = "<!-- /pdf-checkboxes -->"

TYPE_COLORS = {
    "info": ("#00a6c0", "#e5f8fb"),
    "note": ("#3978e8", "#edf3ff"),
    "tip": ("#00a98f", "#e5faf6"),
    "success": ("#00ad49", "#e6f8ed"),
    "question": ("#58bd14", "#f0fae8"),
    "warning": ("#e98200", "#fff4e5"),
    "failure": ("#e64949", "#ffebeb"),
    "danger": ("#df143d", "#ffe7ec"),
    "example": ("#7044e6", "#f1edff"),
}

ICON_NAMES = {
    "info": "info",
    "note": "paperclip",
    "tip": "flame",
    "success": "check",
    "question": "circle-question-mark",
    "warning": "triangle-alert",
    "failure": "octagon-alert",
    "danger": "zap",
    "example": "flask-conical",
    "maintenance": "wrench",
    "task": "square",
}


@dataclass(frozen=True)
class ContentItem:
    kind: str
    markup: str
    checked: bool = False


@dataclass(frozen=True)
class Admonition:
    kind: str
    icon_kind: str
    title: str
    content: tuple[ContentItem, ...]


class AcroFormCheckbox(Flowable):
    """A printable, unchecked PDF form checkbox for use inside flowable tables."""

    def __init__(self, name: str, tooltip: str, size: float = 11) -> None:
        super().__init__()
        self.name = name
        self.tooltip = tooltip
        self.width = size
        self.height = size
        self.size = size

    def draw(self) -> None:
        draw_checkbox_shell(self.canv, self.size)

        self.canv.acroForm.checkbox(
            name=self.name,
            tooltip=self.tooltip,
            checked=False,
            buttonStyle="check",
            shape="square",
            fillColor=None,
            borderColor=None,
            textColor=HexColor("#4051b5"),
            borderWidth=0,
            size=self.size,
            x=0,
            y=0,
            annotationFlags="print",
            fieldFlags="",
            relative=True,
        )


class StaticCheckbox(Flowable):
    """A non-interactive checkbox which preserves the Markdown checked state."""

    def __init__(self, *, checked: bool, size: float = 12) -> None:
        super().__init__()
        self.checked = checked
        self.width = size
        self.height = size
        self.size = size

    def draw(self) -> None:
        draw_checkbox_shell(self.canv, self.size)
        if not self.checked:
            return

        scale = self.size / 11
        self.canv.saveState()
        self.canv.setStrokeColor(HexColor("#4051b5"))
        self.canv.setLineWidth(1.5 * scale)
        self.canv.setLineCap(1)
        self.canv.setLineJoin(1)
        check = self.canv.beginPath()
        check.moveTo(2.2 * scale, 5.4 * scale)
        check.lineTo(4.4 * scale, 3.2 * scale)
        check.lineTo(8.9 * scale, 8.0 * scale)
        self.canv.drawPath(check, stroke=1, fill=0)
        self.canv.restoreState()


def draw_checkbox_shell(canvas, size: float) -> None:
    canvas.saveState()
    canvas.setFillColor(HexColor("#ffffff"))
    canvas.setStrokeColor(HexColor("#8b949e"))
    canvas.setLineWidth(0.8)
    canvas.roundRect(
        0,
        0,
        size,
        size,
        size * 0.205,
        stroke=1,
        fill=1,
    )
    canvas.restoreState()


@dataclass
class CheckboxRenderer:
    """Create consistently styled checkbox flowables with unique field names."""

    fillable: bool
    prefix: str | None = None
    _field_number: int = field(default=0, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.fillable and not self.prefix:
            raise ValueError("Fillable PDF checkboxes require a field-name prefix")
        if not self.fillable and self.prefix is not None:
            raise ValueError(
                "A field-name prefix is only valid for fillable checkboxes"
            )

    def checkbox(
        self,
        *,
        tooltip: str,
        checked: bool = False,
        size: float | None = None,
    ) -> Flowable:
        name = None
        if self.fillable:
            self._field_number += 1
            name = f"{self.prefix}-{self._field_number}"
        return checkbox_flowable(
            fillable=self.fillable,
            name=name,
            tooltip=tooltip,
            checked=checked,
            size=size,
        )


def checkbox_flowable(
    *,
    fillable: bool,
    name: str | None = None,
    tooltip: str | None = None,
    checked: bool = False,
    size: float | None = None,
) -> Flowable:
    """Create either an interactive form field or a printable static box."""
    if fillable:
        if not name:
            raise ValueError("Fillable PDF checkboxes require a unique field name")
        return AcroFormCheckbox(
            name=name,
            tooltip=tooltip or name,
            size=size or 11,
        )
    if name is not None:
        raise ValueError("Non-fillable PDF checkboxes cannot have a field name")
    return StaticCheckbox(checked=checked, size=size or 12)


def source_revision() -> str:
    """Return the current short Git revision, with a CI-safe fallback."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short=8", "HEAD"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return os.environ.get("GITHUB_SHA", "unknown")[:8]


SOURCE_REVISION = source_revision()


def strip_front_matter(source: str) -> str:
    if not source.startswith("---\n"):
        return source
    parts = source.split("---", 2)
    return parts[2].lstrip() if len(parts) == 3 else source


def parse_markdown_fragment(
    source: str,
    *,
    extensions: list[str],
    extension_configs: dict | None = None,
) -> ET.Element:
    """Render Markdown and return an XML-compatible fragment root."""
    checkbox_marker_count = source.count(STATIC_CHECKBOXES_START) + source.count(
        FILLABLE_CHECKBOXES_START
    )
    if checkbox_marker_count != source.count(CHECKBOXES_END):
        raise ValueError("PDF checkbox mode markers must have matching end markers")
    if checkbox_marker_count:
        source = source.replace(
            STATIC_CHECKBOXES_START,
            '<div class="pdf-checkboxes-static" markdown="1">',
        )
        source = source.replace(
            FILLABLE_CHECKBOXES_START,
            '<div class="pdf-checkboxes-fillable" markdown="1">',
        )
        source = source.replace(CHECKBOXES_END, "</div>")
        if "md_in_html" not in extensions:
            extensions = [*extensions, "md_in_html"]
    rendered = markdown.markdown(
        strip_front_matter(source),
        extensions=extensions,
        extension_configs=extension_configs or {},
    )
    # ElementTree requires explicit values for HTML boolean attributes.
    rendered = re.sub(
        r"(?<=\s)(disabled|checked|markdown)(?=[\s/>])",
        r'\1="\1"',
        rendered,
    )
    rendered = re.sub(
        r"&([A-Za-z][A-Za-z0-9]+);",
        lambda match: (
            f"&#{name2codepoint[match.group(1)]};"
            if match.group(1) in name2codepoint
            else match.group(0)
        ),
        rendered,
    )
    return ET.fromstring(f"<root>{rendered}</root>")


def class_names(element: ET.Element) -> set[str]:
    return set(element.attrib.get("class", "").split())


def checkbox_renderer_for(
    element: ET.Element,
    default: CheckboxRenderer,
) -> CheckboxRenderer:
    """Apply an optional PDF-only checkbox mode marker to an element."""
    classes = class_names(element)
    if "pdf-checkboxes-static" in classes:
        return CheckboxRenderer(fillable=False)
    if "pdf-checkboxes-fillable" in classes:
        if not default.fillable:
            raise ValueError(
                "A fillable checkbox marker requires a fillable default renderer"
            )
        return default
    return default


def direct_child_with_class(element: ET.Element, class_name: str) -> ET.Element:
    for child in element:
        if class_name in class_names(child):
            return child
    raise ValueError(f"Missing .{class_name} below <{element.tag}>")


def tab_blocks(tab_set: ET.Element) -> list[tuple[str, ET.Element]]:
    """Return the paired labels and content blocks from a rendered tab set."""
    labels_element = direct_child_with_class(tab_set, "tabbed-labels")
    content_element = direct_child_with_class(tab_set, "tabbed-content")
    labels = ["".join(label.itertext()).strip() for label in labels_element]
    blocks = [
        child for child in content_element if "tabbed-block" in class_names(child)
    ]
    if len(labels) != len(blocks):
        raise ValueError(
            f"Tab label/content mismatch: {len(labels)} labels, {len(blocks)} blocks"
        )
    return list(zip(labels, blocks, strict=True))


def inline_markup(element: ET.Element) -> str:
    result = escape(element.text or "")
    wrappers = {
        "strong": ("<b>", "</b>"),
        "b": ("<b>", "</b>"),
        "em": ("<i>", "</i>"),
        "i": ("<i>", "</i>"),
        "sub": ("<sub>", "</sub>"),
        "sup": ("<super>", "</super>"),
        "code": ('<font name="Courier">', "</font>"),
    }

    for child in element:
        if child.tag == "input":
            child_markup = ""
        elif child.tag in {"img", "figure"}:
            child_markup = ""
        elif child.tag == "br":
            child_markup = "<br/>"
        elif child.tag == "a":
            href = escape(child.attrib.get("href", ""), {'"': "&quot;"})
            if href.startswith("#"):
                child_markup = inline_markup(child)
            else:
                child_markup = f'<a href="{href}">{inline_markup(child)}</a>'
        else:
            opening, closing = wrappers.get(child.tag, ("", ""))
            child_markup = f"{opening}{inline_markup(child)}{closing}"
        result += child_markup + escape(child.tail or "")

    result = " ".join(result.split())
    return re.sub(r":[a-z0-9_-]+:\{\s*[^}]*\}", "", result).strip()


def parse_admonition(element: ET.Element) -> Admonition:
    classes = element.attrib.get("class", "").split()
    kind = next((name for name in classes if name != "admonition"), "note")
    icon_kind = (
        "maintenance"
        if any(name.startswith("maintenance-") for name in classes)
        else kind
    )
    title = kind.title()
    content: list[ContentItem] = []

    for child in element:
        if "admonition-title" in class_names(child) or child.tag == "summary":
            title = "".join(child.itertext()).strip()
        elif child.tag == "p":
            content.append(ContentItem("paragraph", inline_markup(child)))
        elif child.tag in {"ul", "ol"}:
            for index, item in enumerate(child.findall("./li"), start=1):
                if "task-list-item" in class_names(item):
                    item_kind = "task"
                elif child.tag == "ol":
                    item_kind = "number"
                else:
                    item_kind = "bullet"
                markup = inline_markup(item)
                if item_kind == "number":
                    markup = f"{index}. {markup}"
                input_element = item.find(".//input")
                checked = (
                    input_element is not None and "checked" in input_element.attrib
                )
                content.append(ContentItem(item_kind, markup, checked))
        elif "admonition" in class_names(child):
            nested = parse_admonition(child)
            nested_markup = " ".join(item.markup for item in nested.content)
            content.append(
                ContentItem(
                    "paragraph",
                    f"<b>{escape(nested.title)}:</b> {nested_markup}",
                )
            )

    return Admonition(kind, icon_kind, title, tuple(content))


@lru_cache(maxsize=None)
def _svg_icon(kind: str, color_hex: str, size: float) -> Drawing:
    icon_name = ICON_NAMES.get(kind, ICON_NAMES["note"])
    source_path = ICON_DIRECTORY / f"{icon_name}.svg"
    if not source_path.exists():
        raise FileNotFoundError(f"Zensical icon not found: {source_path}")

    source = source_path.read_text(encoding="utf-8").replace("currentColor", color_hex)
    drawing = svg2rlg(BytesIO(source.encode("utf-8")))
    if drawing is None:
        raise ValueError(f"Could not parse SVG icon: {source_path}")

    scale = size / 24
    drawing.translate(0, ICON_VERTICAL_OFFSET)
    drawing.scale(scale, scale)
    drawing.width = size
    drawing.height = size
    return drawing


def status_icon(kind: str, color_hex: str, size: float = 14) -> Drawing:
    return deepcopy(_svg_icon(kind, color_hex, size))


def styles() -> dict[str, ParagraphStyle]:
    return {
        "title": ParagraphStyle(
            "Title",
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=26,
            textColor=HexColor("#17191c"),
            spaceAfter=12,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle",
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=HexColor("#4051b5"),
            spaceAfter=12,
        ),
        "heading": ParagraphStyle(
            "Heading2",
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=19,
            textColor=HexColor("#17191c"),
            spaceBefore=10,
            spaceAfter=8,
        ),
        "body": ParagraphStyle(
            "Body",
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=HexColor("#25282d"),
            spaceAfter=8,
        ),
        "box_title": ParagraphStyle(
            "BoxTitle",
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=11,
            textColor=HexColor("#202328"),
        ),
        "box_body": ParagraphStyle(
            "BoxBody",
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=HexColor("#25282d"),
        ),
    }


def admonition_table(
    admonition: Admonition,
    available_width: float,
    style: dict[str, ParagraphStyle],
    *,
    fillable_checkboxes: bool = False,
    checkbox_prefix: str | None = None,
    checkbox_renderer: CheckboxRenderer | None = None,
) -> Table:
    if checkbox_renderer is None:
        checkbox_renderer = CheckboxRenderer(
            fillable=fillable_checkboxes,
            prefix=checkbox_prefix,
        )
    elif fillable_checkboxes or checkbox_prefix is not None:
        raise ValueError(
            "Pass either a checkbox renderer or checkbox flag options, not both"
        )

    accent_hex, background_hex = TYPE_COLORS.get(admonition.kind, TYPE_COLORS["note"])
    accent = HexColor(accent_hex)
    background = HexColor(background_hex)
    rows: list[list[object]] = [
        [
            status_icon(admonition.icon_kind, accent_hex),
            Paragraph(escape(admonition.title), style["box_title"]),
        ],
    ]

    for item in admonition.content:
        if item.kind == "task":
            icon: object = checkbox_renderer.checkbox(
                tooltip=f"{admonition.title}: checklist item",
                checked=item.checked,
            )
        elif item.kind == "bullet":
            icon = Paragraph("&#8226;", style["box_body"])
        else:
            icon = ""
        rows.append([icon, Paragraph(item.markup, style["box_body"])])

    table = Table(
        rows,
        colWidths=[0.27 * inch, available_width - 0.27 * inch],
        hAlign="LEFT",
        splitByRow=1,
        repeatRows=1,
        cornerRadii=[6, 6, 6, 6],
    )
    commands: list[tuple] = [
        ("BACKGROUND", (0, 0), (-1, -1), background),
        ("BOX", (0, 0), (-1, -1), 0.5, accent),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (0, -1), 8),
        ("RIGHTPADDING", (0, 0), (0, -1), 2),
        ("LEFTPADDING", (1, 0), (1, -1), 2),
        ("RIGHTPADDING", (1, 0), (1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, 0), 7),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
        ("TOPPADDING", (0, 1), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 3),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 6),
    ]
    if len(rows) > 1:
        commands.append(("NOSPLIT", (0, 0), (-1, 1)))
    table.setStyle(TableStyle(commands))
    return table


def create_document(
    destination: Path, *, title: str, subject: str
) -> SimpleDocTemplate:
    return SimpleDocTemplate(
        str(destination),
        pagesize=LETTER,
        leftMargin=0.62 * inch,
        rightMargin=0.62 * inch,
        topMargin=0.62 * inch,
        bottomMargin=0.55 * inch,
        title=title,
        author="Upstream Data Inc",
        subject=subject,
    )


def draw_page_frame(canvas, document, *, title: str, section: str) -> None:
    width, height = LETTER
    canvas.saveState()
    canvas.setTitle(title)
    canvas.setAuthor("Upstream Data Inc")

    canvas.setFillColor(HexColor("#4051b5"))
    canvas.setFont("Helvetica-Bold", 8)
    canvas.drawString(document.leftMargin, height - 0.38 * inch, "UPSTREAM DATA")
    canvas.setFillColor(HexColor("#6b7178"))
    canvas.setFont("Helvetica", 7)
    canvas.drawRightString(
        width - document.rightMargin,
        height - 0.38 * inch,
        section,
    )

    canvas.setStrokeColor(HexColor("#d9dce1"))
    canvas.line(
        document.leftMargin,
        0.42 * inch,
        width - document.rightMargin,
        0.42 * inch,
    )
    canvas.setFillColor(HexColor("#6b7178"))
    canvas.setFont("Helvetica", 7)
    canvas.drawString(
        document.leftMargin,
        0.25 * inch,
        f"2026 / UPSTREAM DATA INC. / REV {SOURCE_REVISION}",
    )
    canvas.drawRightString(
        width - document.rightMargin,
        0.25 * inch,
        f"Page {document.page}",
    )
    canvas.restoreState()


def page_frame(*, title: str, section: str) -> Callable[[object, object], None]:
    """Create a ReportLab page callback with the standard header and footer."""

    def render(canvas, document) -> None:
        draw_page_frame(canvas, document, title=title, section=section)

    return render
