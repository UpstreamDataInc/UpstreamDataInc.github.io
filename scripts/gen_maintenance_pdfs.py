#!/usr/bin/env python3
"""Generate native, engine-specific Maintenance PDFs from the Markdown source."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    Spacer,
    Table,
)

from docs_pdf import (
    ROOT,
    Admonition,
    admonition_table,
    class_names,
    create_document,
    inline_markup,
    page_frame,
    parse_admonition,
    parse_markdown_fragment,
    styles,
    tab_blocks,
)

SOURCE = ROOT / "docs" / "maintenance.md"
OUTPUT = ROOT / "docs" / "downloads" / "maintenance"

ENGINE_FILES = {
    "5.7L GM": "5-7l-gm.pdf",
    "6.7LT PSI": "6-7lt-psi.pdf",
    "11LT PSI": "11lt-psi.pdf",
    "13LT PSI": "13lt-psi.pdf",
    "22LT Mesa": "22lt-mesa.pdf",
}


@dataclass(frozen=True)
class MaintenanceDocument:
    title: str
    introduction: str
    fluids: dict[str, tuple[Admonition, ...]]
    shared_checklist_admonitions: tuple[Admonition, ...]
    checklists: dict[str, tuple[Admonition, ...]]


def parse_tab_set(tab_set: ET.Element) -> dict[str, tuple[Admonition, ...]]:
    parsed: dict[str, tuple[Admonition, ...]] = {}
    for label, block in tab_blocks(tab_set):
        parsed[label] = tuple(
            parse_admonition(child)
            for child in block
            if "admonition" in class_names(child)
        )
    return parsed


def parse_document(source_path: Path) -> MaintenanceDocument:
    root = parse_markdown_fragment(
        source_path.read_text(encoding="utf-8"),
        extensions=[
            "admonition",
            "pymdownx.tabbed",
            "pymdownx.tasklist",
            "pymdownx.tilde",
            "tables",
        ],
        extension_configs={"pymdownx.tabbed": {"alternate_style": True}},
    )
    children = list(root)

    title_element = next(child for child in children if child.tag == "h1")
    title_index = children.index(title_element)
    intro_element = next(
        (child for child in children[title_index + 1 :] if child.tag == "p"),
        None,
    )
    tab_sets = [child for child in children if "tabbed-set" in class_names(child)]
    if len(tab_sets) != 2:
        raise ValueError(f"Expected two Maintenance tab sets, found {len(tab_sets)}")

    between_tabs = children[children.index(tab_sets[0]) + 1 : children.index(tab_sets[1])]
    document = MaintenanceDocument(
        title="".join(title_element.itertext()).strip(),
        introduction=inline_markup(intro_element) if intro_element is not None else "",
        fluids=parse_tab_set(tab_sets[0]),
        shared_checklist_admonitions=tuple(
            parse_admonition(child)
            for child in between_tabs
            if "admonition" in class_names(child)
        ),
        checklists=parse_tab_set(tab_sets[1]),
    )

    expected = set(ENGINE_FILES)
    if set(document.fluids) != expected or set(document.checklists) != expected:
        raise ValueError(
            "Maintenance tabs do not match the configured engine PDF names"
        )
    return document


def generate_pdf(document: MaintenanceDocument, engine: str, destination: Path) -> None:
    style = styles()
    title = f"Maintenance - {engine}"
    pdf = create_document(
        destination,
        title=title,
        subject=f"Engine maintenance requirements and checklist for {engine}",
    )
    available_width = pdf.width

    def interval_table(admonition: Admonition, interval_number: int) -> Table:
        table = admonition_table(
            admonition,
            available_width,
            style,
            fillable_checkboxes=True,
            checkbox_prefix=f"maintenance-{destination.stem}-{interval_number}",
        )
        _, table_height = table.wrap(available_width, pdf.height)
        if table_height + 7 > pdf.height:
            raise ValueError(
                f"{engine}: service interval {admonition.title!r} exceeds one PDF page"
            )
        return table

    story: list[object] = [
        Paragraph(escape(document.title), style["title"]),
        Paragraph(escape(engine), style["subtitle"]),
    ]
    if document.introduction:
        story.append(Paragraph(document.introduction, style["body"]))
    story.append(Paragraph("Engine fluid requirements", style["heading"]))

    for admonition in document.fluids[engine]:
        story.extend(
            [admonition_table(admonition, available_width, style), Spacer(1, 7)]
        )

    checklist = document.checklists[engine]
    first_interval = [Paragraph("Engine Maintenance Checklist", style["heading"])]
    first_admonitions = (*document.shared_checklist_admonitions, checklist[0])
    for interval_number, admonition in enumerate(first_admonitions, start=1):
        first_interval.extend(
            [interval_table(admonition, interval_number), Spacer(1, 7)]
        )
    story.append(KeepTogether(first_interval))
    for interval_number, admonition in enumerate(
        checklist[1:], start=len(first_admonitions) + 1
    ):
        story.append(
            KeepTogether([interval_table(admonition, interval_number), Spacer(1, 7)])
        )

    frame = page_frame(
        title=title,
        section=f"MAINTENANCE | {engine}",
    )
    pdf.build(story, onFirstPage=frame, onLaterPages=frame)


def main() -> None:
    document = parse_document(SOURCE)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for engine, filename in ENGINE_FILES.items():
        destination = OUTPUT / filename
        generate_pdf(document, engine, destination)
        print(f"Generated {destination.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
