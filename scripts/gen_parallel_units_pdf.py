#!/usr/bin/env python3
"""Generate a native PDF version of the Parallel Generators guide."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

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

SOURCE = ROOT / "docs" / "parallel-units.md"
OUTPUT = ROOT / "docs" / "downloads" / "parallel-units.pdf"
WRENCH_ADMONITIONS = {
    "tip",
    "success",
    "question",
    "warning",
    "failure",
    "danger",
    "example",
}


def parse_source() -> ET.Element:
    return parse_markdown_fragment(
        SOURCE.read_text(encoding="utf-8"),
        extensions=[
            "attr_list",
            "admonition",
            "pymdownx.details",
            "pymdownx.superfences",
            "pymdownx.tabbed",
            "pymdownx.tasklist",
            "pymdownx.tilde",
            "md_in_html",
            "pymdownx.blocks.caption",
            "tables",
        ],
        extension_configs={
            "pymdownx.tabbed": {"alternate_style": True},
            "pymdownx.tasklist": {"custom_checkbox": True},
        },
    )


def list_item_markup(item: ET.Element) -> str:
    copy = deepcopy(item)
    for child in list(copy):
        if child.tag in {"ul", "ol"}:
            copy.remove(child)
    return inline_markup(copy)


def list_flowables(
    element: ET.Element,
    style: dict[str, ParagraphStyle],
    available_width: float,
    checkbox_renderer: CheckboxRenderer,
    depth: int = 0,
) -> list[object]:
    flowables: list[object] = []
    ordered = element.tag == "ol"

    for index, item in enumerate(element.findall("./li"), start=1):
        is_task = "task-list-item" in class_names(item)
        if is_task:
            input_element = item.find(".//input")
            marker: object = checkbox_renderer.checkbox(
                tooltip=f"Parallel Generators: checklist item {index}",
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
                        depth + 1,
                    )
                )

    flowables.append(Spacer(1, 5))
    return flowables


def image_flowables(
    element: ET.Element,
    style: dict[str, ParagraphStyle],
    available_width: float,
) -> list[object]:
    image_element = element.find(".//img")
    if image_element is None:
        return []

    source = image_element.attrib.get("src", "")
    source_path = ROOT / "docs" / source
    if not source_path.exists():
        raise FileNotFoundError(f"Parallel guide image not found: {source_path}")

    image = Image(str(source_path))
    max_width = available_width * 0.86
    max_height = 5.4 * inch
    scale = min(max_width / image.imageWidth, max_height / image.imageHeight, 1)
    image.drawWidth = image.imageWidth * scale
    image.drawHeight = image.imageHeight * scale
    image.hAlign = "CENTER"
    result: list[object] = [Spacer(1, 4), image]

    caption = element.find(".//figcaption")
    if caption is not None:
        result.append(Paragraph(inline_markup(caption), style["caption"]))
    result.append(Spacer(1, 8))
    return result


def render_node(
    element: ET.Element,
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
    if element.tag == "h3":
        return [
            Paragraph(escape("".join(element.itertext()).strip()), style["subheading"])
        ]
    if element.tag == "p":
        if element.find(".//img") is not None:
            return image_flowables(element, style, available_width)
        return [Paragraph(inline_markup(element), style["body"])]
    if element.tag in {"ul", "ol"}:
        return list_flowables(element, style, available_width, checkbox_renderer)
    if element.tag == "figure":
        return image_flowables(element, style, available_width)

    classes = class_names(element)
    if "admonition" in classes:
        admonition = parse_admonition(element)
        if admonition.kind in WRENCH_ADMONITIONS:
            admonition = replace(admonition, icon_kind="maintenance")
        table = admonition_table(admonition, available_width, style)
        _, table_height = table.wrap(available_width, page_height)
        group: object = table
        if table_height + 7 <= page_height:
            group = KeepTogether([table, Spacer(1, 7)])
        return [group]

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
                        style,
                        available_width,
                        page_height,
                        checkbox_renderer,
                    )
                )
        return result

    result: list[object] = []
    for child in element:
        result.extend(
            render_node(
                child,
                style,
                available_width,
                page_height,
                checkbox_renderer,
            )
        )
    return result


def generate_pdf() -> None:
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
        }
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    title = "Parallel Generators"
    pdf = create_document(
        OUTPUT,
        title=title,
        subject="Startup, synchronization, and shutdown of parallel generators",
    )
    available_width = pdf.width
    root = parse_source()
    checkbox_renderer = CheckboxRenderer(fillable=True, prefix="parallel-units")
    story: list[object] = []
    for child in root:
        story.extend(
            render_node(
                child,
                style,
                available_width,
                pdf.height,
                checkbox_renderer,
            )
        )

    frame = page_frame(
        title=title,
        section="OPERATIONS | PARALLEL GENERATORS",
    )
    pdf.build(story, onFirstPage=frame, onLaterPages=frame)
    print(f"Generated {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    generate_pdf()
