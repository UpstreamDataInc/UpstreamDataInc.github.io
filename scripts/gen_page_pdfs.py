#!/usr/bin/env python3
"""Generate native PDFs for documentation pages without specialized layouts."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from svglib.svglib import svg2rlg

from docs_pdf import (
    ROOT,
    CheckboxRenderer,
    admonition_table,
    checkbox_renderer_for,
    class_names,
    create_document,
    inline_markup,
    page_frame,
    parse_admonition,
    parse_markdown_fragment,
    styles,
    tab_blocks,
)

DOCS = ROOT / "docs"
OUTPUT = DOCS / "downloads"
EXCLUDED_SOURCES = {
    DOCS / "changelogs" / "loadsync" / "index.md",
    DOCS / "contact.md",
    DOCS / "maintenance.md",
    DOCS / "parallel-units.md",
}
MARKDOWN_EXTENSIONS = [
    "attr_list",
    "admonition",
    "pymdownx.details",
    "pymdownx.superfences",
    "pymdownx.tabbed",
    "pymdownx.tasklist",
    "pymdownx.tilde",
    "pymdownx.smartsymbols",
    "md_in_html",
    "pymdownx.blocks.caption",
    "tables",
]
MARKDOWN_CONFIG = {
    "pymdownx.tabbed": {"alternate_style": True},
    "pymdownx.tasklist": {"custom_checkbox": True},
}


def discover_sources() -> list[Path]:
    return [path for path in sorted(DOCS.rglob("*.md")) if path not in EXCLUDED_SOURCES]


def destination_for(source: Path) -> Path:
    relative = source.relative_to(DOCS)
    if source.name == "index.md" and relative.parent != Path("."):
        return OUTPUT / relative.parent.with_suffix(".pdf")
    return OUTPUT / relative.with_suffix(".pdf")


def parse_source(source: Path) -> ET.Element:
    return parse_markdown_fragment(
        source.read_text(encoding="utf-8"),
        extensions=MARKDOWN_EXTENSIONS,
        extension_configs=MARKDOWN_CONFIG,
    )


def page_title(root: ET.Element, source: Path) -> str:
    heading = root.find("./h1")
    if heading is not None:
        return "".join(heading.itertext()).strip()
    return source.stem.replace("-", " ").title()


def list_item_markup(item: ET.Element) -> str:
    copy = deepcopy(item)
    for child in list(copy):
        if child.tag in {"ul", "ol", "figure", "details", "table"} or (
            child.tag == "div" and "admonition" in class_names(child)
        ):
            copy.remove(child)
    return inline_markup(copy)


def list_flowables(
    element: ET.Element,
    style: dict[str, ParagraphStyle],
    available_width: float,
    checkbox_renderer: CheckboxRenderer,
    *,
    source: Path,
    document_title: str,
    page_height: float,
    depth: int = 0,
) -> list[object]:
    flowables: list[object] = []
    ordered = element.tag == "ol"

    for index, item in enumerate(element.findall("./li"), start=1):
        if "task-list-item" in class_names(item):
            input_element = item.find(".//input")
            marker: object = checkbox_renderer.checkbox(
                tooltip=f"{document_title}: checklist item {index}",
                checked=(
                    input_element is not None and "checked" in input_element.attrib
                ),
                size=11,
            )
        else:
            marker_text = f"{index}." if ordered else "&#8226;"
            marker = Paragraph(marker_text, style["body"])

        indent = min(depth * 0.18 * inch, 0.54 * inch)
        marker_width = 0.28 * inch
        row = Table(
            [[marker, Paragraph(list_item_markup(item), style["body"])]],
            colWidths=[marker_width, available_width - indent - marker_width],
            hAlign="LEFT",
        )
        row.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (0, 0), indent),
                    ("RIGHTPADDING", (0, 0), (0, 0), 3),
                    ("LEFTPADDING", (1, 0), (1, 0), 0),
                    ("RIGHTPADDING", (1, 0), (1, 0), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 1),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        flowables.append(row)

        for nested in item:
            if nested.tag in {"ul", "ol"}:
                flowables.extend(
                    list_flowables(
                        nested,
                        style,
                        available_width,
                        checkbox_renderer,
                        source=source,
                        document_title=document_title,
                        page_height=page_height,
                        depth=depth + 1,
                    )
                )
            elif (
                nested.tag == "figure"
                or nested.tag == "details"
                or (nested.tag == "div" and "admonition" in class_names(nested))
            ):
                flowables.extend(
                    render_node(
                        nested,
                        source=source,
                        document_title=document_title,
                        style=style,
                        available_width=available_width,
                        page_height=page_height,
                        checkbox_renderer=checkbox_renderer,
                    )
                )

    flowables.append(Spacer(1, 5))
    return flowables


def scaled_image(path: Path, available_width: float) -> Image | Drawing:
    max_width = available_width * 0.82
    max_height = 5.4 * inch
    if path.suffix.lower() == ".svg":
        image = svg2rlg(str(path))
        if image is None:
            raise ValueError(f"Could not parse SVG image: {path}")
        width, height = image.width, image.height
    else:
        image = Image(str(path))
        width, height = image.imageWidth, image.imageHeight

    scale = min(max_width / width, max_height / height, 1)
    if isinstance(image, Image):
        image.drawWidth = width * scale
        image.drawHeight = height * scale
    else:
        image.scale(scale, scale)
        image.width = width * scale
        image.height = height * scale
    image.hAlign = "CENTER"
    return image


def image_flowables(
    element: ET.Element,
    source: Path,
    style: dict[str, ParagraphStyle],
    available_width: float,
) -> list[object]:
    image_element = element.find(".//img")
    if image_element is None:
        return []

    image_source = image_element.attrib.get("src", "")
    if image_source.startswith(("http://", "https://")):
        return [Paragraph(escape(image_source), style["body"])]
    image_path = (source.parent / image_source).resolve()
    if not image_path.exists():
        raise FileNotFoundError(f"Documentation image not found: {image_path}")

    result: list[object] = [Spacer(1, 4), scaled_image(image_path, available_width)]
    caption = element.find(".//figcaption")
    if caption is not None:
        result.append(Paragraph(inline_markup(caption), style["caption"]))
    result.append(Spacer(1, 8))
    return result


def table_flowable(
    element: ET.Element,
    style: dict[str, ParagraphStyle],
    available_width: float,
) -> list[object]:
    rows: list[list[object]] = []
    for row in element.findall(".//tr"):
        cells = [
            Paragraph(inline_markup(cell), style["box_body"])
            for cell in row
            if cell.tag in {"th", "td"}
        ]
        if cells:
            rows.append(cells)
    if not rows:
        return []

    column_count = max(len(row) for row in rows)
    for row in rows:
        row.extend([""] * (column_count - len(row)))
    table = Table(
        rows,
        colWidths=[available_width / column_count] * column_count,
        repeatRows=1,
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#edf3ff")),
                ("GRID", (0, 0), (-1, -1), 0.4, HexColor("#c9ced6")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return [table, Spacer(1, 8)]


def render_node(
    element: ET.Element,
    *,
    source: Path,
    document_title: str,
    style: dict[str, ParagraphStyle],
    available_width: float,
    page_height: float,
    checkbox_renderer: CheckboxRenderer,
) -> list[object]:
    checkbox_renderer = checkbox_renderer_for(element, checkbox_renderer)
    if element.tag == "h1":
        return [Paragraph(escape("".join(element.itertext()).strip()), style["title"])]
    if element.tag == "h2":
        return [
            Paragraph(escape("".join(element.itertext()).strip()), style["heading"])
        ]
    if element.tag in {"h3", "h4", "h5", "h6"}:
        return [
            Paragraph(escape("".join(element.itertext()).strip()), style["subheading"])
        ]
    if element.tag == "p":
        if element.find(".//img") is not None:
            return image_flowables(element, source, style, available_width)
        return [Paragraph(inline_markup(element), style["body"])]
    if element.tag in {"ul", "ol"}:
        return list_flowables(
            element,
            style,
            available_width,
            checkbox_renderer,
            source=source,
            document_title=document_title,
            page_height=page_height,
        )
    if element.tag == "figure":
        return image_flowables(element, source, style, available_width)
    if element.tag == "table":
        return table_flowable(element, style, available_width)
    if element.tag == "hr":
        rule = Table([[""]], colWidths=[available_width], rowHeights=[1])
        rule.setStyle(
            TableStyle([("LINEABOVE", (0, 0), (-1, -1), 0.5, HexColor("#c9ced6"))])
        )
        return [Spacer(1, 5), rule, Spacer(1, 5)]
    if element.tag == "pre":
        code = escape("".join(element.itertext()).rstrip()).replace("\n", "<br/>")
        block = Table(
            [[Paragraph(code, style["code"])]],
            colWidths=[available_width],
            cornerRadii=[4, 4, 4, 4],
        )
        block.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), HexColor("#f3f4f6")),
                    ("BOX", (0, 0), (-1, -1), 0.4, HexColor("#d9dce1")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        return [block, Spacer(1, 7)]

    classes = class_names(element)
    if element.tag == "details":
        table = admonition_table(
            parse_admonition(element),
            available_width,
            style,
            checkbox_renderer=checkbox_renderer,
        )
        _, table_height = table.wrap(available_width, page_height)
        result: list[object]
        if table_height + 7 <= page_height:
            result = [KeepTogether([table, Spacer(1, 7)])]
        else:
            result = [table]
        for figure in element.findall(".//figure"):
            result.extend(image_flowables(figure, source, style, available_width))
        return result

    if "admonition" in classes:
        table = admonition_table(
            parse_admonition(element),
            available_width,
            style,
            checkbox_renderer=checkbox_renderer,
        )
        _, table_height = table.wrap(available_width, page_height)
        if table_height + 7 <= page_height:
            result = [KeepTogether([table, Spacer(1, 7)])]
        else:
            result = [table]
        for child in element:
            if child.tag == "details" or (
                child.tag == "div" and "admonition" in class_names(child)
            ):
                result.extend(
                    render_node(
                        child,
                        source=source,
                        document_title=document_title,
                        style=style,
                        available_width=available_width,
                        page_height=page_height,
                        checkbox_renderer=checkbox_renderer,
                    )
                )
        return result

    if "tabbed-set" in classes:
        result: list[object] = []
        for index, (label, block) in enumerate(tab_blocks(element)):
            if index:
                result.append(PageBreak())
            result.append(Paragraph(escape(label), style["tab_heading"]))
            for child in block:
                result.extend(
                    render_node(
                        child,
                        source=source,
                        document_title=document_title,
                        style=style,
                        available_width=available_width,
                        page_height=page_height,
                        checkbox_renderer=checkbox_renderer,
                    )
                )
        return result

    result: list[object] = []
    for child in element:
        result.extend(
            render_node(
                child,
                source=source,
                document_title=document_title,
                style=style,
                available_width=available_width,
                page_height=page_height,
                checkbox_renderer=checkbox_renderer,
            )
        )
    return result


def document_styles() -> dict[str, ParagraphStyle]:
    style = styles()
    style.update(
        {
            "subheading": ParagraphStyle(
                "Subheading",
                parent=style["heading"],
                fontSize=11.5,
                leading=14,
                spaceBefore=7,
                spaceAfter=5,
            ),
            "tab_heading": ParagraphStyle(
                "TabHeading",
                parent=style["heading"],
                fontSize=12,
                leading=15,
                textColor=HexColor("#4051b5"),
                spaceBefore=8,
                spaceAfter=5,
            ),
            "caption": ParagraphStyle(
                "Caption",
                parent=style["body"],
                fontSize=7.5,
                leading=10,
                alignment=1,
                textColor=HexColor("#6b7178"),
                spaceBefore=3,
                spaceAfter=5,
            ),
            "code": ParagraphStyle(
                "Code",
                parent=style["body"],
                fontName="Courier",
                fontSize=7.5,
                leading=10,
                spaceAfter=0,
            ),
        }
    )
    return style


def generate_pdf(source: Path) -> Path:
    root = parse_source(source)
    title = page_title(root, source)
    destination = destination_for(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    pdf = create_document(
        destination,
        title=title,
        subject=f"Upstream Data documentation: {title}",
    )
    relative_stem = source.relative_to(DOCS).with_suffix("").as_posix()
    checkbox_renderer = CheckboxRenderer(
        fillable=True,
        prefix=f"page-{relative_stem.replace('/', '-')}",
    )
    style = document_styles()
    story: list[object] = []
    for child in root:
        story.extend(
            render_node(
                child,
                source=source,
                document_title=title,
                style=style,
                available_width=pdf.width,
                page_height=pdf.height,
                checkbox_renderer=checkbox_renderer,
            )
        )

    frame = page_frame(
        title=title,
        section=f"DOCUMENTATION | {title.upper()}",
    )
    pdf.build(story, onFirstPage=frame, onLaterPages=frame)
    return destination


def main() -> None:
    for source in discover_sources():
        destination = generate_pdf(source)
        print(f"Generated {destination.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
