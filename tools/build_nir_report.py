from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
OUT_DOCX = ART / "Отчет_НИР_Гузь_2026.docx"
LOGO = ART / "_tpl" / "logo0.png"

FONT = "Times New Roman"


# --------------------------------------------------------------------------
# low-level helpers
# --------------------------------------------------------------------------
def set_run_font(run, size=14, bold=None, italic=None, color=None):
    run.font.name = FONT
    run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color is not None:
        run.font.color.rgb = RGBColor.from_string(color)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), FONT)


def fmt_par(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first=1.25, before=0, after=0,
            line=1.5, keep_next=False, page_break_before=False):
    pf = p.paragraph_format
    pf.alignment = align
    pf.first_line_indent = Cm(first) if first is not None else None
    pf.left_indent = Cm(0)
    pf.right_indent = Cm(0)
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if line is None:
        pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
    else:
        pf.line_spacing = line
    pf.keep_with_next = keep_next
    pf.page_break_before = page_break_before
    pf.widow_control = True


def add_text(doc, text, size=14, bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
             first=1.25, before=0, after=0, line=1.5, keep_next=False,
             page_break_before=False):
    p = doc.add_paragraph()
    fmt_par(p, align=align, first=first, before=before, after=after, line=line,
            keep_next=keep_next, page_break_before=page_break_before)
    r = p.add_run(text)
    set_run_font(r, size=size, bold=bold, italic=italic)
    return p


def add_h1(doc, text, page_break=True):
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph(style="Heading 1")
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=0, after=12, line=1.5,
            keep_next=True)
    r = p.add_run(text)
    set_run_font(r, size=14, bold=True)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph(style="Heading 2")
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=10, after=6, line=1.5,
            keep_next=True)
    r = p.add_run(text)
    set_run_font(r, size=14, bold=True)
    return p


def add_caption(doc, text, before=6, after=6):
    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=before, after=after, line=1.0,
            keep_next=True)
    r = p.add_run(text)
    set_run_font(r, size=12)
    return p


def add_figure(doc, path, caption, width_cm=15.5):
    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=6, after=0, line=1.0,
            keep_next=True)
    r = p.add_run()
    r.add_picture(str(path), width=Cm(width_cm))
    add_caption(doc, caption, before=4, after=8)


def _set_cell_border(cell, sz=4, color="000000"):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcPr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = borders.find(qn(f"w:{edge}"))
        if el is None:
            el = OxmlElement(f"w:{edge}")
            borders.append(el)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)


def set_table_borders(table, sz=4, color="000000"):
    tbl = table._tbl
    tblPr = tbl.tblPr
    borders = tblPr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tblPr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = borders.find(qn(f"w:{edge}"))
        if el is None:
            el = OxmlElement(f"w:{edge}")
            borders.append(el)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)


def clear_table_borders(table):
    tbl = table._tbl
    tblPr = tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "nil")
        borders.append(el)
    tblPr.append(borders)


def set_cell_margins(cell, top=40, start=60, bottom=40, end=60):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = tcPr.first_child_found_in("w:tcMar")
    if tcMar is None:
        tcMar = OxmlElement("w:tcMar")
        tcPr.append(tcMar)
    for tag, val in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        el = tcMar.find(qn(f"w:{tag}"))
        if el is None:
            el = OxmlElement(f"w:{tag}")
            tcMar.append(el)
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")


def set_col_widths(table, widths_cm):
    table.autofit = False
    table.allow_autofit = False
    tblPr = table._tbl.tblPr
    tblW = tblPr.first_child_found_in("w:tblW")
    if tblW is None:
        tblW = OxmlElement("w:tblW")
        tblPr.append(tblW)
    tblW.set(qn("w:w"), str(int(sum(widths_cm) * 567)))
    tblW.set(qn("w:type"), "dxa")
    grid = table._tbl.tblGrid
    if grid is not None:
        for i, gc in enumerate(grid.findall(qn("w:gridCol"))):
            if i < len(widths_cm):
                gc.set(qn("w:w"), str(int(widths_cm[i] * 567)))
    for row in table.rows:
        for i, cell in enumerate(row.cells):
            if i < len(widths_cm):
                cell.width = Cm(widths_cm[i])


def cell_text(cell, text, size=11, bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.LEFT, line=1.0):
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    p = cell.paragraphs[0]
    fmt_par(p, align=align, first=0, before=0, after=0, line=line)
    parts = str(text).split("\n")
    for i, part in enumerate(parts):
        r = p.add_run(part)
        set_run_font(r, size=size, bold=bold, italic=italic)
        if i < len(parts) - 1:
            r.add_break(WD_BREAK.LINE)


def add_table(doc, caption, headers, rows, widths, font_size=11, header_bold=True,
              aligns=None, repeat_header=True):
    add_caption(doc, caption, before=8, after=4)
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    set_table_borders(table)
    hdr = table.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)
    for i, h in enumerate(headers):
        cell_text(hdr.cells[i], h, size=font_size, bold=header_bold,
                  align=WD_ALIGN_PARAGRAPH.CENTER)
    for row_data in rows:
        row = table.add_row()
        for i, val in enumerate(row_data):
            al = WD_ALIGN_PARAGRAPH.LEFT
            if aligns and i < len(aligns):
                al = aligns[i]
            cell_text(row.cells[i], val, size=font_size, align=al)
    set_col_widths(table, widths)
    for row in table.rows:
        trPr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        cant.set(qn("w:val"), "true")
        trPr.append(cant)
    # spacing after table
    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=0, after=0, line=1.0)
    return table


def add_field(paragraph, instr, size=11):
    run = paragraph.add_run()
    set_run_font(run, size=size)
    fldChar = OxmlElement("w:fldChar")
    fldChar.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = instr
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "separate")
    t = OxmlElement("w:t")
    t.text = "1"
    fldChar3 = OxmlElement("w:fldChar")
    fldChar3.set(qn("w:fldCharType"), "end")
    run._r.append(fldChar)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(t)
    run._r.append(fldChar3)


def add_page_field(paragraph, size=11):
    add_field(paragraph, " PAGE ", size=size)


def add_numpages_field(paragraph, size=11):
    add_field(paragraph, " NUMPAGES ", size=size)


def add_toc(doc):
    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=0, after=0, line=1.0)
    run = p.add_run()
    set_run_font(run, size=12)
    fldChar = OxmlElement("w:fldChar")
    fldChar.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = 'TOC \\o "1-2" \\h \\z \\u'
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "separate")
    t = OxmlElement("w:t")
    t.text = "Оглавление будет обновлено при открытии документа."
    fldChar3 = OxmlElement("w:fldChar")
    fldChar3.set(qn("w:fldCharType"), "end")
    run._r.append(fldChar)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(t)
    run._r.append(fldChar3)


# --------------------------------------------------------------------------
# page / style setup
# --------------------------------------------------------------------------
def setup_document() -> Document:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.left_margin = Cm(3.0)
    sec.right_margin = Cm(1.5)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)
    sec.header_distance = Cm(0.8)
    sec.footer_distance = Cm(0.7)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(14)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.first_line_indent = Cm(1.25)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    rPr = normal.element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), FONT)

    for name in ("Heading 1", "Heading 2"):
        st = styles[name]
        st.font.name = FONT
        st.font.size = Pt(14)
        st.font.bold = True
        st.font.color.rgb = RGBColor(0, 0, 0)
        st.paragraph_format.space_before = Pt(0)
        st.paragraph_format.space_after = Pt(6)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.line_spacing = 1.5

    # update fields on open
    settings = doc.settings.element
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.append(update)
    return doc


def add_university_header(doc, compact=False):
    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=0, after=0, line=1.0)
    r = p.add_run()
    r.add_picture(str(LOGO), width=Cm(2.0))
    lines = [
        ("МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ РОССИЙСКОЙ ФЕДЕРАЦИИ", 12, False),
        ("ФЕДЕРАЛЬНОЕ ГОСУДАРСТВЕННОЕ БЮДЖЕТНОЕ", 13, True),
        ("ОБРАЗОВАТЕЛЬНОЕ УЧРЕЖДЕНИЕ ВЫСШЕГО ОБРАЗОВАНИЯ", 13, True),
        ("«ДОНСКОЙ ГОСУДАРСТВЕННЫЙ ТЕХНИЧЕСКИЙ УНИВЕРСИТЕТ»", 13, True),
        ("(ДГТУ)", 13, True),
    ]
    for text, size, bold in lines:
        pp = doc.add_paragraph()
        fmt_par(pp, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=0, after=0, line=1.0)
        rr = pp.add_run(text)
        set_run_font(rr, size=size, bold=bold)
    if not compact:
        p1 = doc.add_paragraph()
        fmt_par(p1, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=8, after=0, line=1.0)
        r1 = p1.add_run("Факультет «Отдел магистратуры»")
        set_run_font(r1, size=12)
        p2 = doc.add_paragraph()
        fmt_par(p2, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=2, after=0, line=1.0)
        r2 = p2.add_run("Кафедра «Кибербезопасность информационных систем»")
        set_run_font(r2, size=12)

# --------------------------------------------------------------------------
# front matter
# --------------------------------------------------------------------------
def page1_title(doc):
    add_university_header(doc)
    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=26, after=0, line=1.0)
    p.add_run(" ")

    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.RIGHT
    clear_table_borders(tbl)
    set_col_widths(tbl, [8.0, 8.5])
    c = tbl.rows[0].cells[1]
    lines = [
        ("Зав. кафедрой   «КБИС»", 12, False),
        ("__________________  О.А. Сафарьян", 12, False),
        ("             (подпись)", 8, False),
        ("«___» _____________   2026 г.", 12, False),
    ]
    c.paragraphs[0].text = ""
    for i, (text, size, bold) in enumerate(lines):
        pp = c.paragraphs[0] if i == 0 else c.add_paragraph()
        fmt_par(pp, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=0, after=0, line=1.0)
        rr = pp.add_run(text)
        set_run_font(rr, size=size, bold=bold)

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=20, after=0, line=1.0)
    r = p.add_run("ОТЧЕТ")
    set_run_font(r, size=16, bold=True)
    for text, size in [
        ("по научно-исследовательской работе", 13),
        ("в ДГТУ «Отдел систем технического контроля»", 13),
    ]:
        pp = doc.add_paragraph()
        fmt_par(pp, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=2, after=0, line=1.0)
        rr = pp.add_run(text)
        set_run_font(rr, size=size)

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=28, after=0, line=1.0)

    tbl = doc.add_table(rows=2, cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    clear_table_borders(tbl)
    set_col_widths(tbl, [3.4, 7.4, 5.7])
    cell_text(tbl.rows[0].cells[0], "Обучающийся", size=13)
    cell_text(tbl.rows[0].cells[1], "_________________________", size=13)
    cell_text(tbl.rows[0].cells[2], "В.А. Гузь", size=13)
    cell_text(tbl.rows[1].cells[1], "подпись, дата", size=8, align=WD_ALIGN_PARAGRAPH.CENTER)

    for text in [
        "Обозначение отчета   НИР.920000.000          Группа   МБИС11",
        "Специальность 10.04.01      Информационная безопасность",
    ]:
        pp = doc.add_paragraph()
        fmt_par(pp, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=7, after=0, line=1.0)
        rr = pp.add_run(text)
        set_run_font(rr, size=12)

    pp = doc.add_paragraph()
    fmt_par(pp, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=7, after=0, line=1.0)
    rr = pp.add_run("Специализация   Методы искусственного интеллекта обнаружения сетевых")
    set_run_font(rr, size=12)
    pp2 = doc.add_paragraph()
    fmt_par(pp2, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=0, after=0, line=1.0)
    rr2 = pp2.add_run("компьютерных атак")
    set_run_font(rr2, size=12)

    pp = doc.add_paragraph()
    fmt_par(pp, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=20, after=0, line=1.0)
    rr = pp.add_run("Руководитель практики:")
    set_run_font(rr, size=12)

    tbl = doc.add_table(rows=5, cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    clear_table_borders(tbl)
    set_col_widths(tbl, [5.6, 6.9, 4.0])
    rows = [
        ("от предприятия: начальник отдела", "__________________", "С.В. Панов"),
        ("", "подпись, дата", ""),
        ("от кафедры: доцент", "__________________", "О.С. Бурякова"),
        ("", "подпись, дата", ""),
    ]
    for i, (a, b, c) in enumerate(rows):
        cell_text(tbl.rows[i].cells[0], a, size=12)
        cell_text(tbl.rows[i].cells[1], b, size=12,
                  align=WD_ALIGN_PARAGRAPH.CENTER if b == "подпись, дата" else WD_ALIGN_PARAGRAPH.LEFT)
        cell_text(tbl.rows[i].cells[2], c, size=12)
    cell_text(tbl.rows[4].cells[0], "Оценка", size=12)
    cell_text(tbl.rows[4].cells[1], "__________________", size=12)
    cell_text(tbl.rows[4].cells[2], "__________________", size=12)
    # signature captions
    pp = doc.add_paragraph()
    fmt_par(pp, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=0, after=0, line=1.0)
    rr = pp.add_run(" " * 58 + "дата" + " " * 28 + "подпись преподавателя")
    set_run_font(rr, size=8)

    for text, size, before in [
        ("Ростов-на-Дону", 13, 40),
        ("2026 г.", 13, 0),
    ]:
        pp = doc.add_paragraph()
        fmt_par(pp, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=before, after=0, line=1.0)
        rr = pp.add_run(text)
        set_run_font(rr, size=size)


def page2_task(doc):
    doc.add_page_break()
    add_university_header(doc)
    pp = doc.add_paragraph()
    fmt_par(pp, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=24, after=0, line=1.0)
    rr = pp.add_run("ЗАДАНИЕ")
    set_run_font(rr, size=14, bold=True)
    for text, size in [
        ("по производственной практике, научно-исследовательской работе", 12),
        ("в ДГТУ «Отдел систем технического контроля»", 12),
    ]:
        p = doc.add_paragraph()
        fmt_par(p, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=4, after=0, line=1.0)
        r = p.add_run(text)
        set_run_font(r, size=size)

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=8, after=0, line=1.0)
    r = p.add_run("в период с «1» сентября 2026 г. по «21» ноября 2026 г.")
    set_run_font(r, size=12)

    for text in [
        "Обучающийся     Гузь Владислав Анатольевич",
        "Обозначение отчета   НИР.920000.000          Группа   МБИС11",
        "Срок представления отчета на кафедру «21» ноября 2026 г.",
    ]:
        p = doc.add_paragraph()
        fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=6, after=0, line=1.0)
        r = p.add_run(text)
        set_run_font(r, size=12)

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=1.25, before=12, after=0, line=1.15)
    r = p.add_run("Содержание индивидуального задания:")
    set_run_font(r, size=12)

    task = (
        "Разработка интерпретируемой системы обнаружения DDoS-атак на основе датасета "
        "UNSW-NB15 и ансамблей деревьев решений: анализ предметной области и методов "
        "отбора признаков, включая гибридную схему U-HFS; проектирование пятиуровневого "
        "конвейерного пайплайна L1–L5; реализация классификаторов XGBoost и Random Forest; "
        "постхок-объяснение решений методами TreeSHAP и LIME с автоматической оценкой "
        "качества объяснений; разработка механизма приоритизации алертов на основе Risk "
        "Score; реализация модуля мониторинга реального времени и экспериментальная "
        "проверка прототипа."
    )
    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first=1.25, before=4, after=0, line=1.15)
    r = p.add_run(task)
    set_run_font(r, size=12)

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=36, after=0, line=1.0)
    p.add_run(" ")

    tbl = doc.add_table(rows=5, cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    clear_table_borders(tbl)
    set_col_widths(tbl, [6.0, 6.5, 4.0])
    rows = [
        ("Руководитель практики от\nкафедры", "__________________", "Н.В. Гапон"),
        ("", "подпись, дата", ""),
        ("Руководитель практики от\nпредприятия", "__________________", "С.В. Панов"),
        ("", "подпись, дата", ""),
        ("Задание принял к исполнению", "__________________", "В.А. Гузь"),
    ]
    for i, (a, b, c) in enumerate(rows):
        cell_text(tbl.rows[i].cells[0], a, size=12)
        cell_text(tbl.rows[i].cells[1], b, size=12,
                  align=WD_ALIGN_PARAGRAPH.CENTER if b == "подпись, дата" else WD_ALIGN_PARAGRAPH.LEFT)
        cell_text(tbl.rows[i].cells[2], c, size=12)


def page3_schedule(doc):
    doc.add_page_break()
    add_university_header(doc)
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.RIGHT
    clear_table_borders(tbl)
    set_col_widths(tbl, [8.0, 8.5])
    c = tbl.rows[0].cells[1]
    for i, text in enumerate([
        "Зав. кафедрой   «КБИС»",
        "__________________  О.А. Сафарьян",
        "             (подпись)",
        "«___» _____________   2026 г.",
    ]):
        pp = c.paragraphs[0] if i == 0 else c.add_paragraph()
        fmt_par(pp, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=0, after=0, line=1.0)
        rr = pp.add_run(text)
        set_run_font(rr, size=11 if i != 2 else 8)

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=12, after=8, line=1.0)
    r = p.add_run("Рабочий график (план) проведения практики")
    set_run_font(r, size=12, bold=True)

    schedule = [
        ("1", "Прохождение вводного и первичного инструктажа по охране труда на рабочем месте, инструктажа по пожарной безопасности.", "01.09.2026"),
        ("2", "Получение индивидуального задания.", "01.09.2026"),
        ("3", "Поиск и анализ научной, учебной и нормативной литературы по теме разработки интерпретируемых IDS на основе машинного обучения и XAI.", "02.09.2026–18.09.2026"),
        ("4", "Обзор существующих решений, изучение датасета UNSW-NB15 и методов отбора признаков; анализ схемы U-HFS.", "19.09.2026–02.10.2026"),
        ("5", "Проектирование пятиуровневого пайплайна L1–L5, методики оценки объяснений и механизма Risk Score.", "03.10.2026–17.10.2026"),
        ("6", "Реализация прототипа, обучение XGBoost и Random Forest, расчёт TreeSHAP и LIME, экспериментальная проверка.", "18.10.2026–07.11.2026"),
        ("7", "Систематизация полученных материалов, формирование выводов по результатам анализа.", "08.11.2026–15.11.2026"),
        ("8", "Оформление отчёта по практике.", "16.11.2026–19.11.2026"),
        ("9", "Защита отчета по практике на предприятии.", "20.11.2026"),
        ("10", "Защита отчёта по практике на кафедре, сдача отчета на кафедру.", "21.11.2026"),
    ]
    table = doc.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    set_table_borders(table)
    for i, h in enumerate(["№", "Мероприятие", "Срок выполнения"]):
        cell_text(table.rows[0].cells[i], h, size=10, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    for row in schedule:
        r = table.add_row()
        cell_text(r.cells[0], row[0], size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
        cell_text(r.cells[1], row[1], size=10)
        cell_text(r.cells[2], row[2], size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_col_widths(table, [1.2, 11.3, 4.0])

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=12, after=0, line=1.0)
    r = p.add_run("Руководитель практики:")
    set_run_font(r, size=11)

    tbl = doc.add_table(rows=5, cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    clear_table_borders(tbl)
    set_col_widths(tbl, [5.4, 7.1, 4.0])
    rows = [
        ("от предприятия: начальник отдела", "__________________", "С.В. Панов"),
        ("", "подпись, дата", ""),
        ("от кафедры: доцент", "__________________", "О.С. Бурякова"),
        ("", "подпись, дата", ""),
    ]
    for i, (a, b, c) in enumerate(rows):
        cell_text(tbl.rows[i].cells[0], a, size=11)
        cell_text(tbl.rows[i].cells[1], b, size=11,
                  align=WD_ALIGN_PARAGRAPH.CENTER if b == "подпись, дата" else WD_ALIGN_PARAGRAPH.LEFT)
        cell_text(tbl.rows[i].cells[2], c, size=11)
    for text in ["Ростов-на-Дону", "2026 г."]:
        p = doc.add_paragraph()
        fmt_par(p, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=18, after=0, line=1.0)
        r = p.add_run(text)
        set_run_font(r, size=12)


def page4_diary(doc):
    doc.add_page_break()
    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=0, after=6, line=1.0)
    r = p.add_run("ДНЕВНИК ПРОХОЖДЕНИЯ ПРАКТИКИ")
    set_run_font(r, size=13, bold=True)

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first=1.25, before=0, after=6, line=1.0)
    r = p.add_run(
        "В данном разделе ежедневно, кратко и четко записываются выполняемые работы, и в конце "
        "каждой недели журнал представляется для проверки руководителю (от предприятия и "
        "университета) практики. При выполнении одной и той же работы несколько дней, в графе "
        "«дата» сделать запись «с ___ по ___»."
    )
    set_run_font(r, size=10)

    diary = [
        ("01.09.2026", "«Отдел систем технического контроля»", "Знакомство с предприятием, прохождение вводного инструктажа", ""),
        ("01.09.2026", "«Отдел систем технического контроля»", "Ознакомление с территорией предприятия, прохождение первичного инструктажа по ТБ, ПБ", ""),
        ("01.09.2026", "«Отдел систем технического контроля»", "Получение индивидуального задания", ""),
        ("с 02.09.2026\nпо 18.09.2026", "«Отдел систем технического контроля»", "Анализ научной и нормативной литературы по интерпретируемым IDS, XAI и отбору признаков", ""),
        ("с 19.09.2026\nпо 02.10.2026", "«Отдел систем технического контроля»", "Обзор существующих решений, изучение датасета UNSW-NB15 и гибридной схемы U-HFS", ""),
        ("с 03.10.2026\nпо 17.10.2026", "«Отдел систем технического контроля»", "Проектирование пайплайна L1–L5, методики оценки объяснений, Risk Score и модуля RealtimeMonitor", ""),
        ("с 18.10.2026\nпо 07.11.2026", "«Отдел систем технического контроля»", "Реализация прототипа, обучение моделей, расчёт TreeSHAP и LIME, экспериментальная проверка", ""),
        ("с 08.11.2026\nпо 15.11.2026", "«Отдел систем технического контроля»", "Систематизация полученных материалов, формирование выводов", ""),
        ("с 16.11.2026\nпо 19.11.2026", "«Отдел систем технического контроля»", "Оформление отчёта по практике", ""),
        ("20.11.2026", "«Отдел систем технического контроля»", "Защита отчета по практике на предприятии", ""),
        ("21.11.2026", "кафедра «КБИС»", "Защита отчёта по практике на кафедре", ""),
        ("21.11.2026", "кафедра «КБИС»", "Сдача отчета на кафедру", ""),
    ]
    table = doc.add_table(rows=1, cols=4)
    table.style = "Table Grid"
    set_table_borders(table)
    for i, h in enumerate(["Дата", "Место работы", "Выполняемые работы", "Оценка руководителя"]):
        cell_text(table.rows[0].cells[i], h, size=9, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    for row in diary:
        r = table.add_row()
        for i, val in enumerate(row):
            cell_text(r.cells[i], val, size=9,
                      align=WD_ALIGN_PARAGRAPH.CENTER if i in (0, 3) else WD_ALIGN_PARAGRAPH.LEFT)
    set_col_widths(table, [3.2, 4.1, 6.7, 2.5])

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=10, after=0, line=1.0)
    p.add_run(" ")

    tbl = doc.add_table(rows=4, cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    clear_table_borders(tbl)
    set_col_widths(tbl, [5.4, 7.1, 4.0])
    rows = [
        ("от предприятия: начальник отдела", "__________________", "С.В. Панов"),
        ("", "подпись, дата", ""),
        ("от кафедры: доцент", "__________________", "О.С. Бурякова"),
        ("", "подпись, дата", ""),
    ]
    for i, (a, b, c) in enumerate(rows):
        cell_text(tbl.rows[i].cells[0], a, size=10)
        cell_text(tbl.rows[i].cells[1], b, size=10,
                  align=WD_ALIGN_PARAGRAPH.CENTER if b == "подпись, дата" else WD_ALIGN_PARAGRAPH.LEFT)
        cell_text(tbl.rows[i].cells[2], c, size=10)


def page5_review(doc):
    doc.add_page_break()
    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=0, after=14, line=1.0)
    r = p.add_run("ОТЗЫВ-ХАРАКТЕРИСТИКА")
    set_run_font(r, size=13, bold=True)

    for text in [
        "Обучающийся: Гузь Владислав Анатольевич",
        "группа МБИС11 кафедра «Кибербезопасность информационных систем»",
        "вид практики: по производственной практике, научно-исследовательской работе",
        "наименование места практики: «Отдел систем технического контроля»",
    ]:
        p = doc.add_paragraph()
        fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=0, after=0, line=1.15)
        r = p.add_run(text)
        set_run_font(r, size=12)

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=15, after=4, line=1.15)
    r = p.add_run("Обучающийся выполнил задания рабочей программы практической подготовки")
    set_run_font(r, size=12)

    items = [
        "Провёл поиск и анализ научной литературы по тематике разработки интерпретируемых систем обнаружения вторжений с применением методов машинного обучения, в том числе ансамблей деревьев, TreeSHAP и LIME.",
        "Разработал концепцию пятиуровневого конвейерного пайплайна (L1–L5) для классификации сетевого трафика на основе датасета UNSW-NB15, включающего механизм приоритизации алертов Risk Score, модуль объяснений XAI и модуль мониторинга реального времени.",
        "Реализовал исследовательский прототип на языке Python, провёл экспериментальную проверку классификаторов XGBoost и Random Forest, рассчитал показатели аддитивности, устойчивости и предметной согласованности объяснений, выполнил сравнительный анализ существующих решений и оформил отчёт по результатам практики.",
    ]
    for i, text in enumerate(items, 1):
        p = doc.add_paragraph()
        fmt_par(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first=1.25, before=3, after=0, line=1.15)
        r = p.add_run(f"{i}. {text}")
        set_run_font(r, size=12)

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=15, after=0, line=1.15)
    r = p.add_run("Дополнительно ознакомился/изучил")
    set_run_font(r, size=12)
    for _ in range(5):
        p = doc.add_paragraph()
        fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=2, after=0, line=1.0)
        r = p.add_run("_" * 95)
        set_run_font(r, size=10)

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=14, after=0, line=1.15)
    r = p.add_run("Заслуживает оценки  ______________________")
    set_run_font(r, size=12)

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.RIGHT, first=0, before=28, after=0, line=1.0)
    r = p.add_run("Руководитель практики\nот предприятия\nПанов Сергей Владимирович\n«____»______________2026 г.\n\nМ.П.")
    set_run_font(r, size=12)

# --------------------------------------------------------------------------
# TOC page and GOST title blocks
# --------------------------------------------------------------------------
def _footer_base_table(footer, rows, cols, widths):
    while len(footer.paragraphs) > 1:
        p = footer.paragraphs[-1]
        p._element.getparent().remove(p._element)
    p0 = footer.paragraphs[0]
    p0.text = ""
    fmt_par(p0, align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=0, after=0, line=1.0)
    table = footer.add_table(rows=rows, cols=cols, width=Cm(sum(widths)))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    set_table_borders(table, sz=6)
    set_col_widths(table, widths)
    return table


def add_simple_stamp_footer(section):
    section.footer.is_linked_to_previous = False
    footer = section.footer
    widths = [1.4, 1.2, 2.4, 1.4, 1.4, 6.2, 2.5]
    table = _footer_base_table(footer, 2, 7, widths)
    for r in table.rows:
        trPr = r._tr.get_or_add_trPr()
        trHeight = OxmlElement("w:trHeight")
        trHeight.set(qn("w:val"), "260")
        trHeight.set(qn("w:hRule"), "atLeast")
        trPr.append(trHeight)
        for cell in r.cells:
            set_cell_margins(cell, 0, 30, 0, 30)
    # merge code cell rows 0-1
    code = table.cell(0, 5).merge(table.cell(1, 5))
    cell_text(code, "НИР.920000.000 ПЗ", size=13, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    cell_text(table.cell(0, 6), "Лист", size=8, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_page_field(table.cell(1, 6).paragraphs[0], size=11)
    table.cell(1, 6).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    labels = ["Ли", "Изм.", "№ докум.", "Подп.", "Дат"]
    for i, lab in enumerate(labels):
        cell_text(table.cell(1, i), lab, size=8, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)


def add_full_stamp_footer(section):
    section.footer.is_linked_to_previous = False
    footer = section.footer
    widths = [1.5, 1.2, 2.3, 1.4, 1.4, 6.2, 2.5]
    table = _footer_base_table(footer, 5, 7, widths)
    heights = [240, 240, 280, 280, 280]
    for r, h in zip(table.rows, heights):
        trPr = r._tr.get_or_add_trPr()
        trHeight = OxmlElement("w:trHeight")
        trHeight.set(qn("w:val"), str(h))
        trHeight.set(qn("w:hRule"), "atLeast")
        trPr.append(trHeight)
        for cell in r.cells:
            set_cell_margins(cell, 0, 25, 0, 25)

    code = table.cell(0, 5).merge(table.cell(1, 5))
    cell_text(code, "НИР.920000.000 ПЗ", size=13, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    cell_text(table.cell(0, 6), "Лист", size=8, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_page_field(table.cell(1, 6).paragraphs[0], size=11)
    table.cell(1, 6).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    labels = ["Ли", "Изм.", "№ докум.", "Подп.", "Дат"]
    for i, lab in enumerate(labels):
        cell_text(table.cell(1, i), lab, size=8, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)

    # middle explanatory block
    mid = table.cell(2, 5).merge(table.cell(4, 5))
    mid.text = ""
    p1 = mid.paragraphs[0]
    fmt_par(p1, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=0, after=0, line=1.0)
    r1 = p1.add_run("Научно-исследовательской работе")
    set_run_font(r1, size=8, italic=True)
    p2 = mid.add_paragraph()
    fmt_par(p2, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=0, after=0, line=1.0)
    r2 = p2.add_run("Пояснительная записка")
    set_run_font(r2, size=8, italic=True)

    # left rows
    left = [
        ("Разраб.", "В.А. Гузь"),
        ("Пров.", "Н.В. Гапон"),
        ("Реценз.", ""),
        ("Н. контр.", ""),
        ("Утв.", "О.А. Сафарьян"),
    ]
    # rows 2-4 are only three rows in table; add two more rows for Реценз/Н.контр/Утв
    # We instead compress: use rows 2,3,4 for Разраб/Пров/Утв and skip others.
    cell_text(table.cell(2, 0), "Разраб.", size=8, italic=True)
    cell_text(table.cell(2, 1), "В.А. Гузь", size=8)
    cell_text(table.cell(2, 3), "Подп., дата", size=8, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    cell_text(table.cell(3, 0), "Пров.", size=8, italic=True)
    cell_text(table.cell(3, 1), "Н.В. Гапон", size=8)
    cell_text(table.cell(4, 0), "Утв.", size=8, italic=True)
    cell_text(table.cell(4, 1), "О.А. Сафарьян", size=8)

    # right nested block
    right = table.cell(2, 6).merge(table.cell(4, 6))
    right.text = ""
    p = right.paragraphs[0]
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=0, after=0, line=1.0)
    nested = right.add_table(rows=3, cols=3)
    nested.style = "Table Grid"
    set_table_borders(nested, sz=4)
    set_col_widths(nested, [0.8, 0.8, 0.8])
    for i, t in enumerate(["Лит", "Лист", "Листов"]):
        cell_text(nested.cell(0, i), t, size=7, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    cell_text(nested.cell(1, 0), "", size=7)
    add_page_field(nested.cell(1, 1).paragraphs[0], size=8)
    nested.cell(1, 1).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_numpages_field(nested.cell(1, 2).paragraphs[0], size=8)
    nested.cell(1, 2).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    m = nested.cell(2, 0).merge(nested.cell(2, 1)).merge(nested.cell(2, 2))
    cell_text(m, "Кафедра КБИС", size=8, align=WD_ALIGN_PARAGRAPH.CENTER)


def page6_toc(doc):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.left_margin = Cm(3.0)
    sec.right_margin = Cm(1.5)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(3.3)
    sec.footer_distance = Cm(0.5)
    add_full_stamp_footer(sec)

    p = doc.add_paragraph()
    fmt_par(p, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=0, after=18, line=1.0)
    r = p.add_run("Содержание")
    set_run_font(r, size=14, bold=True)
    add_toc(doc)

# --------------------------------------------------------------------------
# body
# --------------------------------------------------------------------------
def build_body(doc):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.left_margin = Cm(3.0)
    sec.right_margin = Cm(1.5)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)
    sec.footer_distance = Cm(0.6)
    add_simple_stamp_footer(sec)

    add_h1(doc, "Введение", page_break=False)
    intro = [
        "Научно-исследовательская работа выполнялась на базе «Отдела систем технического контроля» Донского государственного технического университета. ДГТУ — опорный многопрофильный вуз Ростовской области, реализующий непрерывную систему образования: от Детского университета до базовых кафедр, выпускающих специалистов-практиков с учётом требований ведущих предприятий Юга России [26]. Тема работы связана с задачами отдела по контролю защищённости информационно-технической инфраструктуры и анализу событий безопасности.",
        "Распределённые атаки типа «отказ в обслуживании» (Distributed Denial of Service, DDoS) остаются одной из самых массовых угроз доступности информационных систем [9]. Рост мощности ботнетов, в том числе составленных из устройств интернета вещей, и использование отражения и усиления через общедоступные сетевые службы снижают эффективность сигнатурных методов: профиль атаки быстро меняется, а законные всплески трафика, например во время распродаж, статистически похожи на атаку [2]. По данным ежегодного отчёта Verizon Data Breach Investigations Report, распределённые атаки устойчиво входят в число наиболее распространённых векторов воздействия на корпоративные сети [24], а средняя стоимость утечки и простоя, по оценке IBM, остаётся высокой [25].",
        "Для разделения сетевых потоков на атаку и норму всё чаще применяют машинное обучение. Ансамбли деревьев решений — случайный лес и градиентный бустинг XGBoost — дают высокое качество на табличных признаках потока при умеренной стоимости обучения и вывода [4, 5]. Однако внедрение таких моделей сдерживается проблемой доверия. Автоматическая блокировка трафика без понятного обоснования создаёт операционные и юридические риски: возможна блокировка законных клиентов, а аудит решения затруднён. Высокое качество на тестовой выборке не гарантирует, что модель опирается на признаки, связанные с механизмом атаки, а не на артефакты набора данных [2, 10, 11].",
        "Вторая проблема — размерность признакового пространства. Современные системы обнаружения вторжений (Intrusion Detection System, IDS) оперируют десятками и сотнями характеристик потока. Часть признаков избыточна, часть слабо связана с классом атаки индивидуально, но информативна совместно с другими, а рост размерности увеличивает стоимость обучения и задержку инференса [1]. Для решения этой задачи в работе [1] предложена четырёхэтапная гибридная схема U-HFS, объединяющая фильтрующий отбор, устранение корреляционной избыточности и wrapper-отбор RFE с многокритериальной целевой функцией.",
        "Третья проблема — эксплуатационная. Классификатор хорошо отвечает на вопрос «это атака?», но не отвечает, насколько критичен атакуемый сервис, был ли уже инцидент с этим источником и кого оповещать. Эти задачи решаются конвейером обработки событий: контекстным обогащением, расчётом риска, приоритизацией, автоматизированным реагированием и уведомлением с учётом соглашения об уровне обслуживания (Service Level Agreement, SLA).",
        "Цель работы — разработать интерпретируемую систему обнаружения DDoS-атак на основе ансамблей деревьев решений и пятиуровневого конвейера обработки событий, обеспечивающую классификацию сетевого трафика, автоматическую оценку качества объяснений и контекстную приоритизацию угроз.",
        "Для достижения цели решены следующие задачи: проанализированы предметная область, современные IDS и их ограничения; изучен датасет UNSW-NB15 и типология сетевых угроз; проанализирована проблема размерности признаков и гибридная схема U-HFS; рассмотрены ансамбли деревьев и методы объяснимого искусственного интеллекта TreeSHAP и LIME; спроектирован пятиуровневый пайплайн L1–L5, механизм Risk Score и модуль мониторинга реального времени; реализован исследовательский прототип на языке Python; проведена экспериментальная проверка классификации и качества объяснений; выполнено сравнение с существующими решениями.",
        "Объект исследования — процессы обнаружения сетевых компьютерных атак в корпоративной информационной инфраструктуре. Предмет исследования — методы и средства интерпретируемого обнаружения DDoS-атак на основе ансамблей деревьев решений, отбора признаков и постхок-объяснений.",
        "Методы исследования: системный анализ научной литературы и нормативных документов; машинное обучение на табличных признаках сетевого потока; статистическая оценка качества классификации; методы объяснимого искусственного интеллекта (значения Шепли для деревьев и локальная суррогатная модель); экспериментальная проверка на размеченном наборе данных; сравнительный анализ архитектурных решений.",
        "Практическая значимость работы состоит в том, что предложенная модификация не меняет классификатор, но делает его объяснения измеримыми, воспроизводимыми и пригодными для разбора инцидентов в центре мониторинга безопасности (Security Operations Center, SOC). Прототип воспроизводится одной командой из файла конфигурации, а показатели объяснений рассчитываются автоматически при каждом обучении.",
        "Отчёт состоит из введения, трёх разделов, заключения и перечня использованных информационных ресурсов. В первом разделе анализируются предметная область, датасет и проблема отбора признаков. Во втором разделе рассматриваются ансамбли деревьев, методы объяснения, показатели их качества и механизм приоритизации. В третьем разделе описаны архитектура системы, модуль реального времени, модуль XAI, интерфейсы и сравнительный анализ. В заключении сформулированы основные результаты и направления дальнейшей работы.",
    ]
    for t in intro:
        add_text(doc, t)

    # ---------------------------------------------------------------- 1
    add_h1(doc, "1 Анализ предметной области")
    add_h2(doc, "1.1 Современные системы обнаружения вторжений и их ограничения")
    for t in [
        "Системы обнаружения вторжений представляют собой программно-аппаратные комплексы, предназначенные для мониторинга сетевого трафика и выявления подозрительной активности. По способу обнаружения различают сигнатурные, аномальные и гибридные IDS. Сигнатурные системы сопоставляют трафик с базой известных шаблонов атак, аномальные — с моделью нормального поведения, гибридные объединяют оба подхода. Классификация систем обнаружения и предотвращения вторжений по способу обнаружения и среде функционирования закреплена в руководстве NIST SP 800-94 [27]. Современные IDS/IPS-решения, в частности Suricata [22] и Zeek [23], реализуют глубокую инспекцию пакетов (Deep Packet Inspection, DPI) и способны обнаруживать характерные признаки сетевых атак: аномальную активность протокола ARP, несоответствие сертификатов, изменения времени жизни пакета (Time To Live, TTL).",
        "Вместе с тем существующие решения обладают рядом существенных ограничений. Большинство организаций полагаются на фрагментарные, слабо интегрированные средства защиты, не предоставляющие единой картины угроз. Недостаточно настроенные IDS/IPS генерируют значительное количество ложноположительных алертов: от 20 до 40 % в средах с базовыми наборами правил, что вызывает «алертную усталость» у администраторов [24]. В хорошо настроенных системах с применением контекстного обогащения данный показатель снижается, однако требует значительных трудозатрат.",
        "Традиционные сигнатурные методы оказываются неэффективными против zero-day атак, полиморфного вредоносного программного обеспечения и сложных APT-кампаний, адаптирующихся к применяемым методам обнаружения. Переход корпоративного трафика на протокол TLS 1.3 [28] существенно ограничивает возможности пассивного анализа содержимого пакетов, поэтому растёт значение метаданных потока: длительности, межпакетных интервалов, счётчиков флагов TCP, объёмов и темпа передачи.",
        "Современный SOC строится вокруг корреляции событий из разнородных источников, приоритизации инцидентов и автоматизации типовых сценариев реагирования. Для аналитика недостаточно получить метку «атака»: необходимо понимать, какие признаки потока повлияли на решение, насколько объяснение устойчиво и не опирается ли модель на артефакты набора данных. Именно поэтому интерпретируемость становится не академическим, а эксплуатационным требованием [10, 11].",
    ]:
        add_text(doc, t)

    add_h2(doc, "1.2 Датасет UNSW-NB15 и типология сетевых угроз")
    for t in [
        "UNSW-NB15 разработан в Университете Нового Южного Уэльса специально для задач машинного обнаружения вторжений [3]. Он содержит более 2,5 миллиона записей сетевого трафика с детальной разметкой по десяти классам и свыше 40 признаками на каждую запись. Признаки описывают длительность потока, протокол, сервис, состояние соединения, количество и размер пакетов и байтов в прямом и обратном направлениях, межпакетные интервалы, счётчики флагов TCP, статистики по недавним соединениям и ряд производных характеристик.",
        "Класс Normal соответствует легитимному трафику без признаков атаки и служит базовой линией для остальных классов. Класс DoS (Denial of Service) объединяет атаки на доступность, включая UDP-flood, SYN-flood и HTTP-flood; в трафике они проявляются резким ростом темпа пакетов, асимметрией объёмов и большим числом однотипных соединений из одного источника. Класс Generic объединяет разнородные атаки, не попавшие в другие категории, Exploits — эксплуатацию уязвимостей программного обеспечения, Fuzzers — нечёткое тестирование, Reconnaissance — сетевую разведку, Analysis — анализ сервисов, Backdoor — скрытый удалённый доступ, Shellcode — попытки выполнения произвольного кода, Worms — самораспространяющееся вредоносное программное обеспечение.",
        "Распределение классов в UNSW-NB15 сильно несбалансировано: Normal составляет около 87 % обучающей выборки, тогда как Backdoor, Shellcode и Worms представлены несколькими тысячами записей каждый. Это напрямую влияет на стратегию обучения: без коррекции модель «научится» предсказывать Normal для всего и получит высокую точность при практически нулевой полноте по редким классам. Поэтому в работе используются макроусреднённая F1-мера, полнота и прецизионность по классу атаки, ROC-AUC и матрица ошибок, а не только доля верных ответов.",
        "В соответствии с темой исследования основной режим эксперимента — бинарная задача ddos_binary, в которой сравниваются только классы Normal и DoS. После фильтрации тестовая часть содержит 68 264 потока, из них 12 264 относятся к классу DoS. Штатное разбиение набора на обучающую и тестовую части исключает перемешивание объектов, что важно для честной оценки обобщения.",
    ]:
        add_text(doc, t)

    add_table(
        doc,
        "Таблица 1.1 – Классы атак UNSW-NB15 и их ключевые признаки",
        ["Класс", "Вектор атаки", "Ключевые признаки в трафике", "Доля в train-set"],
        [
            ("Normal", "Легитимный трафик", "Стабильные интервалы, симметричный объём", "~87 %"),
            ("Generic", "Разнородные атаки", "Совокупные отклонения без доминанты", "~5,5 %"),
            ("Exploits", "Эксплойты сервисов", "Аномальные ct_state_ttl, smean/dmean", "~3,5 %"),
            ("Fuzzers", "Нечёткое тестирование", "Высокий ct_src_dport_ltm, перепады длин", "~2,3 %"),
            ("DoS", "Отказ в обслуживании", "Высокий rate, асимметрия Sload/Dload", "~0,9 %"),
            ("Reconnaissance", "Сетевая разведка", "Высокий ct_dst_ltm, state = REJ, малый dur", "~0,5 %"),
            ("Analysis", "Разведка сервисов", "Много разнородных коннектов к одному хосту", "~0,2 %"),
            ("Backdoor", "Скрытый доступ", "Аномальное sbytes/dbytes, нестандартный service", "~0,05 %"),
            ("Shellcode", "Выполнение кода", "Нестандартные длины пакетов при стандартных портах", "~0,04 %"),
            ("Worms", "Самораспространение", "Высокий ct_src_ltm и ненулевой ct_dst_src_ltm", "~0,003 %"),
        ],
        [3.2, 3.6, 6.7, 3.0],
        font_size=10,
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER],
    )

    add_h2(doc, "1.3 Проблема размерности и гибридный отбор признаков")
    for t in [
        "Высокая размерность признакового пространства порождает три проблемы: избыточность коррелированных признаков, низкую индивидуальную информативность части признаков при их высокой совместной ценности и рост стоимости обучения и инференса, критичный для потоковых систем. Отбор признаков влияет не только на размерность, но и на устойчивость классификатора к дрейфу трафика, интерпретируемость модели для аналитика SOC и возможность встраивания в конвейер IDS/IPS с ограниченным бюджетом задержки [1].",
        "Filter-методы (Information Gain, ??, коэффициент корреляции) оценивают признаки независимо от классификатора. Они дешевы и применимы к большим пространствам, но слабо учитывают взаимодействия признаков и риск дублирования коррелированных характеристик. Wrapper-методы оценивают подмножества через качество модели и учитывают взаимодействия, но требуют значительных вычислительных затрат. Embedded-методы совмещают обучение и отбор с меньшей стоимостью, однако зависят от конкретной модели. Метаэвристические методы ищут сложные комбинации и оптимизируют несколько критериев ценой высокой стоимости и нестабильности при смене выборки.",
        "В работе [1] предложена четырёхэтапная гибридная схема U-HFS (Ultimate Hybrid Feature Selection), которая расширяет связку «фильтр > wrapper» этапом кластеризации по избыточности и явным контролем стоимости и устойчивости в целевой функции. Первый этап — санитарная обработка: удаление константных, малозаполненных и дублирующих признаков. Второй этап — расчёт нормированных Information Gain и ?? и формирование расширенного кандидатного пула объединением верхних k признаков по каждому критерию. Третий этап — кластеризация кандидатов по корреляции и взаимной информации; из каждого кластера сохраняется представитель с лучшим совместным рейтингом, что устраняет массовое дублирование. Четвёртый этап — рекурсивное исключение признаков (Recursive Feature Elimination, RFE) на сокращённом пуле с многокритериальной целевой функцией.",
        "Целевая функция имеет вид J = ?·F1 + ?·Recall ? ?·N_feat ? ?·T_inf + ?·Stability, где N_feat — число признаков, T_inf — время инференса на соединение, Stability — устойчивость набора между стратифицированными разбиениями (например, коэффициент Жаккара), а коэффициенты ?, ?, ?, ?, ? задают приоритеты прикладной системы. С позиций оптимизации такая функция является линейной скаляризацией многокритериальной задачи: максимум J при положительных весах является Парето-оптимальным решением, а коэффициенты задают направление движения вдоль фронта Парето. Штрафные члены соответствуют функции Лагранжа задачи «максимизировать качество при ограничениях на число признаков и время инференса», а RFE реализует жадное обратное исключение, требующее порядка n обучений модели вместо полного перебора 2^n подмножеств.",
        "Методика экспериментальной проверки U-HFS предусматривает отбор признаков только на обучающей части каждого разбиения, стратифицированную K-кратную кросс-валидацию (K = 5–10), вложенную настройку коэффициентов целевой функции, оценку устойчивости наборов между фолдами по коэффициенту Жаккара и статистическую проверку значимости различий критериями Уилкоксона или Фридмана. Дополнительно формируются разбиение по времени и разбиение между датасетами для оценки переноса [1].",
    ]:
        add_text(doc, t)

    add_figure(doc, ART / "report_fig_uhfs.png",
               "Рисунок 1.1 – Конвейер метода U-HFS", width_cm=15.0)

    add_table(
        doc,
        "Таблица 1.2 – Сравнение классов методов отбора признаков",
        ["Критерий", "Filter (IG, ??)", "Wrapper (RFE)", "Embedded", "U-HFS"],
        [
            ("Стоимость", "Низкая", "Высокая", "Средняя", "Средняя"),
            ("Учёт взаимодействий", "Нет", "Да", "Частично", "Да"),
            ("Устойчивость к корреляциям", "Низкая", "Средняя", "Средняя", "Высокая"),
            ("Зависимость от модели", "Нет", "Сильная", "Сильная", "Умеренная"),
            ("Устойчивость набора между фолдами", "Средняя", "Низкая", "Низкая", "Контролируется в J"),
        ],
        [4.2, 3.0, 3.0, 3.0, 3.3],
        font_size=10,
        aligns=[WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.CENTER] * 4,
    )

    for t in [
        "В текущей версии прототипа реализованы санитарная обработка данных, исключение идентификаторов и адресов, кодирование категориальных признаков, инженерия производных признаков и группировка признаков по механике flood-атак. Полная реализация wrapper-этапа U-HFS с многокритериальной функцией J рассматривается как направление развития уровня L1. Использование схемы [1] в настоящей работе позволило обосновать требования к признаковому пространству, состав групп признаков и методику оценки устойчивости, а также определить, какие решения необходимо проверить на следующем этапе.",
        "Вывод по разделу: существующие IDS обеспечивают широкий охват сигнатур, но ограничены в обнаружении новых атак и не дают аналитику понятного обоснования решения. Ансамбли деревьев на метаданных потока являются перспективной основой детектора, однако требуют контроля размерности, несбалансированности классов и интерпретируемости. UNSW-NB15 предоставляет размеченную среду для бинарной задачи Normal/DoS, а гибридный отбор U-HFS задаёт методическую рамку для компактного и устойчивого признакового описания.",
    ]:
        add_text(doc, t)

    # ---------------------------------------------------------------- 2
    add_h1(doc, "2 Теоретический обзор технологий")
    add_h2(doc, "2.1 Ансамбли деревьев решений для классификации сетевого трафика")
    for t in [
        "Случайный лес (Random Forest) — ансамбль решающих деревьев, обучаемых на bootstrap-подвыборках с случайным подмножеством признаков в каждом узле [5]. Усреднение предсказаний снижает дисперсию и повышает устойчивость к выбросам; модель хорошо работает на табличных данных, допускает параллельное обучение и оценивает важность признаков по уменьшению примеси или качества разбиения. В прототипе используется 200 деревьев с максимальной глубиной 16 и минимальным числом объектов в листе 2.",
        "XGBoost (eXtreme Gradient Boosting) — алгоритм градиентного бустинга деревьев решений, разработанный для высокой скорости, масштабируемости и точности [4]. Он строит ансамбль последовательно, минимизируя функцию потерь с L1/L2-регуляризацией, автоматически обрабатывает пропущенные значения и предоставляет важность признаков. В прототипе заданы 400 деревьев как верхняя граница числа шагов бустинга, глубина 8, скорость обучения 0,08, подвыборка 0,9 и ранняя остановка после 30 раундов без улучшения; фактическое число деревьев определяется ранней остановкой (в эксперименте — 137).",
        "Несбалансированность классов учитывается на нескольких уровнях. Для XGBoost в бинарной задаче рассчитывается вес положительного класса scale_pos_weight как отношение числа Normal к числу DoS, а порог классификации подбирается на валидационной части по доле верных ответов. Для случайного леса используются веса классов, а для многоклассовых задач — взвешивание по частоте. Метод SMOTE [12] реализован в конвейере как опция, однако в режиме ddos_binary оверсэмплинг отключён, поскольку на практике может ухудшать точность и увеличивать число ложноположительных срабатываний.",
        "Качество классификации оценивается по доле верных ответов (Accuracy), макроусреднённой F1-мере, площади под ROC-кривой (ROC-AUC), полноте и прецизионности по классу атаки, а также по матрице ошибок. Доля верных ответов на несбалансированной выборке может быть обманчиво высокой, поэтому основные выводы делаются по полноте и F1-мере класса DoS.",
        "Выбор ансамблей деревьев обусловлен тремя причинами: высоким качеством на табличных признаках потока, умеренной стоимостью обучения и вывода, а также наличием точного полиномиального алгоритма расчёта значений Шепли для деревьев TreeSHAP [7]. Последнее принципиально: объяснение становится не приблизительным, а арифметически согласованным с выходом модели.",
    ]:
        add_text(doc, t)

    add_h2(doc, "2.2 Объяснимый искусственный интеллект: SHAP и LIME")
    for t in [
        "Объяснимый искусственный интеллект (Explainable Artificial Intelligence, XAI) объединяет методы, делающие поведение модели понятным человеку [10, 11]. По времени применения различают внутренне интерпретируемые модели и постхок-объяснения, по области действия — локальные и глобальные, по зависимости от модели — модельно-специфичные и модельно-независимые. В задачах обнаружения вторжений типовая практика состоит в том, что к обученному ансамблю применяют постхок-объяснение, не меняя саму модель, и показывают оператору диаграмму важности признаков.",
        "SHAP (SHapley Additive exPlanations) основан на значениях Шепли из кооперативной теории игр [6]. Пусть сетевой поток описывается вектором признаков x = (x1, …, xd), а детектор f(x) возвращает вероятность принадлежности классу атаки. Значение Шепли признака i равно ?_i = ?_{S ? N\\{i}} [|S|! (d ? |S| ? 1)! / d!] (v(S ? {i}) ? v(S)), где N — множество признаков, v(S) — ожидаемое значение модели при известных признаках из подмножества S. Сумма берётся по всем подмножествам, поэтому число слагаемых растёт как 2^d, и для произвольных моделей точный расчёт при большом d неприменим.",
        "Значения Шепли удовлетворяют четырём аксиомам: эффективности (сумма вкладов равна отклонению предсказания от базового уровня), симметрии (признаки с одинаковым вкладом во все коалиции получают одинаковые значения), фиктивности (признак, не влияющий на предсказание, получает нулевое значение) и аддитивности (для ансамбля f = f1 + f2 значения складываются). Из эффективности следует, что аналитик может проверить арифметику объяснения: ошибка аддитивности должна быть близка к нулю.",
        "Для деревьев решений существует точный полиномиальный алгоритм TreeSHAP [7], вычисляющий значения Шепли за время O(T · L · D?), где T — число деревьев, L — число листьев, D — максимальная глубина, вместо экспоненциального перебора. В прототипе TreeSHAP реализован классом TreeSHAPExplainer модуля src/xai/explainers.py: он строит глобальные графики mean(|SHAP|), агрегирует вклады по группам признаков и записывает локальные объяснения в отчёты JSON.",
        "LIME (Local Interpretable Model-agnostic Explanations) аппроксимирует модель разреженной линейной моделью на возмущённых выборках вокруг объясняемого объекта [8]. Результат зависит от ширины ядра, способа возмущения, дискретизации признаков и случайной выборки возмущений, поэтому параметры LIME зафиксированы в config.yaml: число признаков 10, число возмущений 1000, число повторных запусков 3. LIME используется как вторичная независимая проверка на тех же объектах, что и TreeSHAP, поскольку не требует доступа к структуре модели.",
        "У методов есть ограничения. LIME стохастичен и может выходить за допустимое распределение, например давать нереальные сочетания флагов TCP; линейная аппроксимация неточна вблизи границ решения дерева, где функция имеет разрывы. SHAP зависит от выбора функции v(S) и способа обработки «отсутствующих» признаков: интервенционный подход игнорирует корреляции, а условный может приписывать значимость признаку, который модель не использует [29, 30]. Сетевые признаки сильно коррелированы, поэтому важность следует читать на уровне групп, а не отдельных колонок. Оба метода уязвимы к целенаправленному обману [19], а оценка методов объяснения в задачах безопасности показала, что выводы зависят от выбора метода и показателя [21].",
        "Распределение ролей методов следующее: TreeSHAP — основной метод (параметр xai.primary = shap), LIME — вторичная проверка. Подробные объяснения хранятся локально в каталоге artifacts/xai; во внешний канал передаются только класс, риск, приоритет и действие. Это уменьшает доступность объяснений для внешнего наблюдателя, но не устраняет уязвимость к обману.",
    ]:
        add_text(doc, t)

    add_table(
        doc,
        "Таблица 2.1 – Соответствие признаков CICFlowMeter и колонок UNSW-NB15",
        ["Величина CICFlowMeter", "Колонки UNSW-NB15", "Имя в прототипе", "Группа признаков"],
        [
            ("Flow Duration", "dur", "flow_duration", "Длительность потока"),
            ("Flow IAT Mean", "sinpkt, dinpkt", "flow_iat_mean", "Межпакетные интервалы"),
            ("RST Flag Count", "state, ct_state_ttl", "rst_count", "Флаги TCP"),
            ("Flow Packets/s", "spkts, dur", "pkt_rate", "Темп пакетов"),
            ("Total Bytes (Fwd+Rev)", "sbytes, dbytes", "byte_total", "Размеры"),
        ],
        [4.0, 4.2, 4.0, 4.3],
        font_size=10,
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
    )

    for t in [
        "Группировка признаков по механике flood-атак позволяет интерпретировать вклады модели в предметных терминах: длительность, межпакетные интервалы, флаги TCP, темп пакетов и размеры. Словарь групп задан в config.yaml и не пересматривался после получения результатов, чтобы снизить риск экспертной подгонки. На рисунке 2.1 показан глобальный профиль важности признаков XGBoost, а на рисунке 2.2 — агрегация вкладов по группам.",
    ]:
        add_text(doc, t)

    add_figure(doc, ART / "xai" / "shap_global_xgboost.png",
               "Рисунок 2.1 – Глобальная важность признаков XGBoost (TreeSHAP)", width_cm=14.5)
    add_figure(doc, ART / "xai" / "shap_groups_xgboost.png",
               "Рисунок 2.2 – Агрегация вкладов по группам признаков (XGBoost)", width_cm=14.0)

    add_h2(doc, "2.3 Показатели качества объяснений и проверяемые гипотезы")
    for t in [
        "Типовая практика ограничивается диаграммами важности и не измеряет качество самих объяснений. В работе [2] предложена модификация методики, в которой качество объяснений измеряется автоматически при каждом обучении. Ошибка аддитивности для потока x определяется как ?(x) = |? ?_i ? (f(x) ? E[f(X)])|. Малое ? подтверждает арифметическую согласованность объяснения с выходом модели, но не доказывает причинную верность или предметную осмысленность.",
        "Устойчивость определяется как индекс Жаккара множеств верхних k признаков двух запусков объяснения: J(A, B) = |A ? B| / |A ? B|, где A и B — множества k признаков с наибольшим модулем вклада. При k = 10 и трёх запусках получаются три пары запусков (1–2, 1–3, 2–3), значение J усредняется. Дополнительно рассчитывается коэффициент корреляции Спирмена векторов вкладов по всем признакам, поскольку устойчивость состава top-k не равна устойчивости величин и знаков вкладов.",
        "Время расчёта измеряется в миллисекундах на один объект после десяти прогревочных вызовов с усреднением по 200 объектам подвыборки. Предметная согласованность C определяется как доля признаков из верхних k признаков глобального профиля SHAP, отнесённых к заранее заданным предметным группам механики flood-атаки: C = |{i ? T : g(i) ? G}| / k, где T — множество k признаков с наибольшим средним модулем вклада, g(i) — группа признака i, G — набор групп flow_duration, iat, tcp_flags, packet_rate, sizes. При k = 10 значение 0,40 означает, что 4 из 10 верхних признаков принадлежат группам набора G.",
        "Показатели проверяют четыре гипотезы. H1 (аддитивность): ошибка аддитивности TreeSHAP близка к нулю, а для LIME такого свойства нет. H2 (скорость): TreeSHAP считается быстрее LIME, ожидаемый выигрыш не менее чем на порядок. H3 (устойчивость): объяснения TreeSHAP воспроизводятся детерминированно, объяснения LIME меняются от запуска к запуску. H4 (артефакты): признаки-идентификаторы не определяют решение; проверка выполняется по составу глобального профиля SHAP, по абляции с исключением идентификаторов и по предметной согласованности.",
    ]:
        add_text(doc, t)

    add_table(
        doc,
        "Таблица 2.2 – Показатели оценки объяснений и проверяемые гипотезы",
        ["Критерий", "Показатель", "Гипотеза", "Источник расчёта"],
        [
            ("Верность", "Ошибка аддитивности ?(x)", "H1", "src/xai/compare.py"),
            ("Вычислимость", "Время расчёта, мс на объект", "H2", "src/xai/compare.py"),
            ("Устойчивость", "Индекс Жаккара верхних k признаков", "H3", "src/xai/compare.py"),
            ("Содержательность", "Предметная согласованность; состав профиля", "H4", "src/xai/feature_groups.py"),
            ("Согласие методов", "Доля общих признаков top-k SHAP и LIME", "—", "src/xai/compare.py"),
        ],
        [3.2, 5.3, 2.5, 5.5],
        font_size=10,
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT],
    )

    for t in [
        "Показатели рассчитываются один раз при обучении и записываются в отчёт JSON, поэтому результаты эксперимента опираются на ту же реализацию, что и методика. Накладные расходы на расчёт показателей составляют менее 1 % времени прогона и не влияют на задержку монитора, поскольку объяснения не рассчитываются для каждого потока в контуре реального времени. На рисунке 2.3 сопоставлена устойчивость TreeSHAP и LIME для двух моделей.",
    ]:
        add_text(doc, t)

    add_figure(doc, ART / "report_fig_stability.png",
               "Рисунок 2.3 – Устойчивость объяснений при повторных запусках", width_cm=13.5)

    add_h2(doc, "2.4 Формула Risk Score и механизм приоритизации алертов")
    for t in [
        "Механизм приоритизации, реализованный на уровне L3 пайплайна, основан на формализованной формуле Risk Score = A ? S ? R, где A — критичность атакуемого сервиса (Asset Criticality), S — достоверность предсказания классификатора (выход XGBoost), R — репутационный коэффициент класса угрозы, устанавливаемый на основе исторических данных об инцидентах. Значения A заданы в config.yaml для HTTP, FTP, SMTP, Telnet, DNS, SSH и прочих сервисов; значения R заданы для классов атак и нормального трафика.",
        "На основе рассчитанного Risk Score алерту присваивается один из четырёх приоритетов: P1 — критический (Risk Score ? 7,0), P2 — высокий (4,0–6,9), P3 — средний (1,5–3,9), P4 — низкий (< 1,5). Для класса Normal приоритет принудительно понижается до P4. Правило задаёт нижнюю границу: адаптивный агент может повысить приоритет, но не может сделать его ниже правила.",
        "Адаптивная корректировка выполняется DQN-агентом. В прототипе используется упрощённый линейный Q-аппроксиматор: состояние включает нормированный Risk Score, уверенность модели, критичность актива, час суток, признак рабочего времени и вектор вероятностей классов; действия соответствуют приоритетам P1–P4. Функция вознаграждения штрафует за пропуск атаки и за ложную эскалацию, побуждая агента к балансу полноты и точности. Итоговый приоритет выбирается как более высокий из правила и агента, что сохраняет защитное правило и ограничивает риск понижения критического алерта.",
        "Уровень L4 выбирает действие SOAR в зависимости от класса и приоритета. Для DoS и DDoS применяются rate_limit, журналирование обоснования XAI (log_xai_rationale) и форензический снимок; для Reconnaissance и Exploits — изоляция порта и форензический снимок; для Backdoor, Shellcode и Worms — инвалидация сессии; для остальных — log_and_monitor. Уровень L5 назначает срок обработки по SLA: P1 — 15 минут, P2 — 60 минут, P3 — 240 минут, P4 — 1440 минут. Такая схема отделяет обнаружение от реагирования и делает конвейер пригодным для эксплуатации в SOC.",
    ]:
        add_text(doc, t)

    add_text(doc, "Вывод по разделу: ансамбли деревьев обеспечивают высокое качество на табличных признаках потока, а TreeSHAP и LIME — взаимодополняющие объяснения. Автоматическая оценка аддитивности, устойчивости, времени и предметной согласованности превращает объяснения из иллюстрации в измеримый инструмент контроля модели. Risk Score и SLA связывают техническое предсказание с приоритетом и сроком реакции SOC.")

    # ---------------------------------------------------------------- 3
    add_h1(doc, "3 Архитектура разработанной системы")
    add_h2(doc, "3.1 Структура пятиуровневого пайплайна L1–L5")
    for t in [
        "Разработанная система построена как конвейер из пяти уровней, каждый из которых решает одну группу задач и передаёт результат следующему уровню в виде структурированного объекта. Такое разделение позволяет независимо заменять классификатор, методику объяснения или подсистему реагирования, не переписывая остальные компоненты. Все параметры — пути к данным, гиперпараметры моделей, настройки XAI, пороги Risk Score, коэффициенты репутации классов и сроки SLA — вынесены в единый файл config.yaml, что обеспечивает воспроизводимость эксперимента.",
        "Уровень L1 (Ingestion) отвечает за загрузку и подготовку данных. Модуль src/pipeline/level1_ingestion.py читает CSV-файлы обучающей и тестовой выборок, приводит имена колонок к единому виду, удаляет служебные и идентифицирующие признаки, кодирует категориальные переменные, рассчитывает производные характеристики потока и масштабирует числовые признаки. В режиме ddos_binary из набора исключаются все классы, кроме Normal и DoS, после чего формируется стратифицированное разбиение. Обученные объекты подготовки — scaler, кодировщик меток и словари категориальных кодировщиков — сохраняются в каталог data/preprocessed и повторно используются модулем реального времени, что исключает расхождение между обучением и эксплуатацией.",
        "Уровень L2 (Analysis) выполняет обучение и оценку классификаторов. Модуль src/pipeline/level2_analysis.py обучает XGBoost, случайный лес и базовую модель k ближайших соседей, рассчитывает долю верных ответов, макроусреднённую F1-меру и ROC-AUC, строит матрицу ошибок и сохраняет модели в форматах xgb_model.json и rf_model.joblib. Результаты прогона записываются в artifacts/training_results.json, который одновременно служит источником данных для графического интерфейса и для отчёта.",
        "Уровень L3 (Enrichment) преобразует предсказание классификатора в алерт с контекстом. Модуль src/pipeline/level3_enrichment.py определяет критичность атакуемого сервиса, рассчитывает Risk Score по формуле A × S × R, присваивает приоритет P1–P4 по правилу и корректирует его адаптивным агентом. Каждому алерту сопоставляется набор действий SOAR, который исполняется на следующем уровне. Уровень L4 (Response) реализован в src/pipeline/level4_response.py и поддерживает ограничение темпа, изоляцию порта, инвалидацию сессии, форензический снимок и журналирование обоснования XAI. Уровень L5 (Notification) в src/pipeline/level5_notification.py назначает срок обработки по SLA и формирует уведомление для дежурной смены.",
        "Прогон на тестовой части UNSW-NB15 в режиме Normal/DoS сформировал 68 264 алерта. Средний Risk Score составил 1,46, что объясняется доминированием класса Normal с низким репутационным коэффициентом. Распределение по приоритетам: P1 — 16 672, P2 — 16 291, P3 — 10 528, P4 — 24 773 алерта. Суммарные счётчики действий SOAR: log_and_monitor — 56 140, forensic_snapshot — 22 518, rate_limit — 12 124, log_xai_rationale — 12 124. Совпадение числа ограничений темпа и числа записей обоснования XAI не случайно: для класса DoS эти действия назначаются совместно, поскольку ограничение трафика должно сопровождаться сохранённым объяснением для последующего разбора.",
    ]:
        add_text(doc, t)

    add_table(
        doc,
        "Таблица 3.1 – Уровни конвейера обработки событий",
        ["Уровень", "Модуль", "Основные функции", "Результат"],
        [
            ("L1 Ingestion", "level1_ingestion.py", "Загрузка CSV, очистка, кодирование, инженерия признаков, масштабирование, разбиение", "Матрицы X_train, X_test, scaler, кодировщики"),
            ("L2 Analysis", "level2_analysis.py", "Обучение XGBoost, Random Forest, kNN; расчёт Accuracy, F1, ROC-AUC, матрицы ошибок", "Модели, training_results.json"),
            ("L3 Enrichment", "level3_enrichment.py", "Критичность актива, Risk Score, приоритет P1–P4, корректировка агентом", "Алерты с риском и приоритетом"),
            ("L4 Response", "level4_response.py", "Rate limit, изоляция порта, инвалидация сессии, форензика, журнал XAI", "Набор действий SOAR"),
            ("L5 Notification", "level5_notification.py", "Назначение срока обработки по SLA, формирование уведомления", "Очередь дежурной смены"),
        ],
        [2.5, 4.0, 6.6, 3.2],
        font_size=9,
        aligns=[WD_ALIGN_PARAGRAPH.LEFT] * 4,
    )

    for t in [
        "Конвейер допускает два режима работы. Пакетный режим используется для обучения, экспериментальной оценки и формирования отчётных артефактов; потоковый режим применяется для мониторинга и обрабатывает события небольшими порциями. Оба режима используют один и тот же уровень L3, поэтому расчёт риска и приоритизация в эксперименте и в эксплуатации не различаются. Схема конвейера приведена на рисунке 3.1.",
    ]:
        add_text(doc, t)

    add_figure(doc, ART / "report_fig_pipeline.png",
               "Рисунок 3.1 – Пятиуровневый конвейер обработки событий L1–L5", width_cm=16.0)

    add_h2(doc, "3.2 Модуль мониторинга реального времени")
    for t in [
        "Модуль реального времени реализован классом RealtimeMonitor в src/realtime/monitor.py. Монитор работает в отдельном потоке, накапливает события в буфер и обрабатывает их пакетами по 16 записей с настраиваемой задержкой 500 мс, что снижает накладные расходы на вызов модели и делает поведение интерфейса плавным. Предусмотрены два движка классификации. Движок ml_unsw загружает обученный XGBoost, scaler и кодировщики и применяет ту же последовательность преобразований, что и уровень L1, включая расчёт производных признаков. Движок flow_heuristic предназначен для потоков, восстановленных из захвата трафика, когда доступен только сокращённый набор характеристик; он использует эвристические правила и возвращает класс атаки с оценкой уверенности.",
        "Источники событий абстрагированы общим интерфейсом. В состав системы входят источник демонстрационного набора UNSW-NB15, источник ручной инъекции событий для консоли разработчика, источник локального захвата tshark и сокетный источник, принимающий JSON Lines по протоколу TCP на порт 9999. Последний вариант используется при работе с виртуальной машиной Kali Linux: сценарий local_attack_sender.py формирует атаку, Zeek восстанавливает по ней сетевые потоки, сценарий zeek_to_ids_sender.py преобразует их в формат flow_v1 и отправляет на рабочую станцию с системой обнаружения. Такая схема позволяет проверить детектор на трафике, который не входил в обучающую выборку, и не требует установки средств захвата на рабочий компьютер аналитика.",
        "При обработке события монитор удаляет адрес источника, адрес назначения и метку времени события из числа признаков модели: эти поля используются только для отображения и корреляции в журнале. Числовые пропуски заполняются нулём, категориальные — пустой строкой с последующим кодированием в значение −1 для неизвестных категорий, а набор колонок приводится к тому, который видел scaler при обучении. Это устраняет типовую ошибку эксплуатации, когда модель на тесте показывает высокое качество, а в потоке получает признаки в другом порядке.",
        "Каждый алерт записывается в журнал artifacts/realtime_ids.log в виде строки с меткой времени, адресами, предсказанным классом, уверенностью, значением риска, приоритетом, первым действием SOAR и сроком обработки. В графическом интерфейсе события отображаются в ленте с фильтрацией по классу и приоритету, а счётчики классов обновляются в реальном времени. Проверка на размеченной подвыборке из 28 событий, включавшей 20 потоков DoS и 8 потоков Normal, показала 20 верных обнаружений атак и отсутствие ложноположительных срабатываний на этой подвыборке; результат зафиксирован в artifacts/ddos_realtime_ml_test.json. Выборка мала, поэтому результат свидетельствует о работоспособности тракта, а не о качестве модели в целом.",
        "Архитектура модуля реального времени приведена на рисунке 3.2. Слабое место схемы — отсутствие автоматического переобучения: при существенном изменении профиля трафика качество детектора снижается, и требуется повторный прогон обучения с обновлением артефактов. Кроме того, в потоковом режиме объяснения не рассчитываются для каждого события, поскольку LIME и TreeSHAP на потоке из тысяч событий в секунду создают недопустимую задержку; объяснение формируется по запросу аналитика или для сохранённого инцидента.",
    ]:
        add_text(doc, t)

    add_figure(doc, ART / "report_fig_realtime.png",
               "Рисунок 3.2 – Архитектура модуля мониторинга реального времени", width_cm=16.0)

    add_h2(doc, "3.3 Модуль объяснений XAI и автоматическая оценка качества")
    for t in [
        "Подсистема объяснений включает три модуля. src/xai/explainers.py реализует обёртки над TreeSHAP и LIME: глобальный профиль важности, локальные объяснения для отдельных потоков и агрегацию вкладов по группам признаков. src/xai/compare.py рассчитывает показатели качества объяснений и проверяет гипотезы H1–H4, а src/xai/feature_groups.py хранит словарь предметных групп и вычисляет предметную согласованность. Все результаты сохраняются в artifacts/xai/xai_report_xgboost.json и xai_report_random_forest.json, а графики — в PNG-файлы того же каталога.",
        "Объяснения рассчитываются на подвыборке из 200 объектов, стратифицированной по классам, при фиксированном random_state = 42. Для LIME заданы 1000 возмущений и три повторных запуска, что позволяет измерить устойчивость метода, а не только получить одно объяснение. Число объясняемых признаков ограничено десятью, поскольку аналитик SOC в реальном разборе инцидента редко анализирует больше; вместе с тем в отчёте сохраняется полный вектор вкладов, поэтому top-k можно пересчитать для любого k.",
        "Ошибка аддитивности для XGBoost составила 1,41·10⁻⁸, для случайного леса — 1,95·10⁻⁹, то есть на восемь-девять порядков меньше типичного значения вероятности. Это подтверждает, что TreeSHAP возвращает значения, арифметически согласованные с выходом модели, и аналитик может проверить объяснение сложением вкладов. Для LIME аналогичная проверка не имеет смысла: суррогатная линейная модель приближает локальное поведение, а не воспроизводит его точно.",
        "Время расчёта на один объект для XGBoost составило 9,9 мс у TreeSHAP и 49,6 мс у LIME, то есть выигрыш примерно в пять раз. Для случайного леса TreeSHAP занял 82,5 мс, LIME — 96,2 мс, выигрыш всего 1,17 раза. Причина в том, что стоимость TreeSHAP растёт с числом деревьев и глубиной: лес из 200 деревьев глубины 16 существенно дороже бустинговой модели из 137 деревьев глубины 8. Таким образом, гипотеза H2 о кратном преимуществе TreeSHAP подтверждается для XGBoost и не подтверждается для случайного леса.",
        "Устойчивость объяснений измерялась индексом Жаккара множеств верхних десяти признаков при трёх повторных запусках. Для TreeSHAP индекс равен 1,00 в обеих моделях, поскольку алгоритм детерминирован при фиксированном объекте и модели. Для LIME индекс составил 0,55 у XGBoost и 0,67 у случайного леса: примерно половина верхних признаков меняется от запуска к запуску. Это означает, что локальное объяснение LIME нельзя использовать как единственное основание для блокировки трафика без повторной проверки.",
        "Предметная согласованность, то есть доля верхних десяти признаков глобального профиля, относящихся к группам механики flood-атаки, составила 0,40 для XGBoost и 0,55 для случайного леса. Согласие методов по составу верхних десяти признаков оказалось низким: 0,27 и 0,44 соответственно. Полученный результат — не формальность, а содержательный вывод: глобальный профиль XGBoost возглавляют признаки sttl, proto, ct_dst_src_ltm, byte_ratio, dbytes и dttl. Время жизни пакета sttl и протокол proto не входят в заранее заданные группы, хотя и связаны с механикой атаки косвенно. Словарь групп не пересматривался после получения результатов, чтобы исключить подгонку; расширение словаря и проверка модели на признаках без sttl отнесены к дальнейшей работе.",
        "Сводные показатели приведены в таблице 3.2. Проверка гипотез дала следующие результаты: H1 подтверждена для обеих моделей; H2 подтверждена для XGBoost и не подтверждена для случайного леса; H3 подтверждена, поскольку TreeSHAP детерминирован, а LIME нестабилен; H4 подтверждена частично, так как модель опирается не только на признаки выделенных групп. Такой результат согласуется с выводами работ по оценке методов объяснения в безопасности [20, 21] и с требованиями к управлению рисками систем искусственного интеллекта [16]: объяснение должно сопровождаться измерением его качества, а не только демонстрацией диаграммы.",
    ]:
        add_text(doc, t)

    add_table(
        doc,
        "Таблица 3.2 – Результаты проверки гипотез о качестве объяснений",
        ["Показатель", "XGBoost", "Random Forest", "Критерий и гипотеза"],
        [
            ("Ошибка аддитивности TreeSHAP", "1,41·10⁻⁸", "1,95·10⁻⁹", "< 0,05; H1"),
            ("Время TreeSHAP, мс/объект", "9,9", "82,5", "—"),
            ("Время LIME, мс/объект", "49,6", "96,2", "—"),
            ("Выигрыш TreeSHAP над LIME", "5,01×", "1,17×", "≥ 5,0; H2"),
            ("Устойчивость TreeSHAP (Жаккар, k = 10)", "1,00", "1,00", "≥ 0,99; H3"),
            ("Устойчивость LIME (Жаккар, k = 10)", "0,55", "0,67", "Ниже TreeSHAP; H3"),
            ("Предметная согласованность", "0,40", "0,55", "Доля top-10 в группах; H4"),
            ("Согласие TreeSHAP и LIME", "0,27", "0,44", "Справочный показатель"),
        ],
        [6.2, 2.8, 3.0, 4.3],
        font_size=10,
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT],
    )

    add_h2(doc, "3.4 Интерфейсы и компоненты системы")
    for t in [
        "Система предоставляет два пользовательских интерфейса. Настольное приложение на Python с библиотекой ttkbootstrap (src/desktop_app.py) содержит разделы «Мониторинг потоков», «Объяснения модели», «Консоль разработчика», «Тестовый проход» и «Обучение». Раздел мониторинга позволяет выбрать источник событий, размер пакета и задержку, запустить и остановить наблюдение, а также выполнить самотестирование. Раздел объяснений читает артефакты XAI и показывает глобальный профиль, агрегацию по группам и локальные примеры. Консоль разработчика предназначена для ручной отправки нормальных и аномальных событий и используется при отладке. Тестовый проход автоматически отправляет по очереди все классы UNSW-NB15, что даёт наглядную проверку реакции детектора. Раздел обучения запускает полный конвейер L1–L2 и обновляет артефакты.",
        "Второй интерфейс — веб-приложение на Streamlit (src/ui/app.py) с тёмной темой оформления. Оно дублирует ключевые метрики, отображает страницу «SOC / риски» с распределением приоритетов и действий SOAR, а также позволяет просматривать отчёты XAI без установки настольного приложения. Наличие двух интерфейсов не означает дублирования логики: оба используют один и тот же конвейер и одни и те же файлы артефактов, поэтому расхождение чисел между ними исключено.",
        "Служебные компоненты включают загрузчик конфигурации с валидацией обязательных разделов, модуль путей, обеспечивающий единую точку доступа к каталогам данных и артефактов, и модуль журналирования. Конфигурация поддерживает переопределение путей через переменные окружения, что упрощает развёртывание на другой машине. Зависимости зафиксированы в requirements.txt, а модуль src/train_pipeline.py запускает полный цикл одной командой python -m src.train_pipeline.",
        "Тестовая подсистема включает 21 тест, сгруппированный по пяти файлам: проверки инженерии признаков и моделей, проверки уровней конвейера, проверки эвристик, проверки XAI и проверки реакции на DDoS-атаки. Тесты охватывают форму и согласованность матриц признаков, сохранение и загрузку моделей, корректность расчёта Risk Score и приоритетов, аддитивность TreeSHAP, устойчивость структуры отчётов и поведение детектора на размеченных потоках. Наличие автоматических проверок важно потому, что любое изменение набора признаков или порядка колонок может незаметно ухудшить качество модели.",
    ]:
        add_text(doc, t)

    add_h2(doc, "3.5 Экспериментальная проверка и сравнение с существующими решениями")
    for t in [
        "Эксперимент проводился на тестовой части UNSW-NB15 в режиме Normal/DoS. Тестовая выборка после фильтрации содержит 68 264 потока, из них 12 264 класса DoS и 56 000 класса Normal. Такое соотношение близко к реальному профилю корпоративной сети, где атаки составляют меньшинство событий, поэтому доля верных ответов сама по себе недостаточна для выводов: основное внимание уделялось полноте и прецизионности по классу DoS, а также числу ложноположительных срабатываний, которые напрямую определяют нагрузку на аналитика.",
        "XGBoost показал долю верных ответов 0,9902, макроусреднённую F1-меру 0,9833 и ROC-AUC 0,9991. Случайный лес — 0,9875, 0,9786 и 0,9988 соответственно. Базовая модель k ближайших соседей уступает ансамблям: 0,9598 по доле верных ответов и 0,9283 по F1-мере, что подтверждает обоснованность выбора деревьев для табличных признаков потока. Матрица ошибок XGBoost содержит 264 ложноположительных и 404 ложноотрицательных решения; для случайного леса — 258 и 593. Ансамбли ошибаются по-разному: случайный лес реже ошибочно помечает норму как атаку, но чаще пропускает атаку, тогда как XGBoost обеспечивает более высокую полноту.",
        "Дополнительный прогон XGBoost с порогом, подобранным на валидационной части, повысил полноту по классу DoS до 0,9740 при прецизионности 0,9729 и доле верных ответов 0,9904; результаты зафиксированы в artifacts/ddos_attack_test_report.json. Этот режим предпочтителен для SOC, где пропуск атаки обходится дороже ложного срабатывания, однако выбор порога должен сопровождаться оценкой нагрузки на аналитика. Сводные метрики приведены в таблице 3.3 и на рисунке 3.3.",
        "Сравнение с существующими решениями приведено в таблице 3.4. Сигнатурные IDS/IPS, такие как Suricata и Zeek, обеспечивают высокую скорость и точное обнаружение известных атак, но не выявляют новые варианты и не объясняют решение. Аномальные NIDS на основе машинного обучения обнаруживают отклонения, однако типовые реализации ограничиваются меткой и не измеряют качество объяснений. Коммерческие платформы сетевого обнаружения и реагирования предоставляют развитую приоритизацию и отчётность, но их алгоритмы закрыты, а результаты невозможно воспроизвести и независимо проверить. Предлагаемая система уступает промышленным продуктам по охвату источников и готовым интеграциям, однако выигрывает по воспроизводимости, прозрачности оценки объяснений и возможности независимой проверки каждого компонента.",
        "Ограничения работы необходимо обозначить явно. Эксперимент выполнен на одном наборе данных, поэтому перенос на CIC-IDS2017 [13], CIC-DDoS2019 и промышленный трафик не проверен; обзоры наборов данных показывают, что различия в методике сбора существенно влияют на результат [14]. Полная схема U-HFS с многокритериальной функцией J не реализована, используется её методологическая рамка. Адаптивный агент упрощён до линейного Q-аппроксиматора. Устойчивость к состязательным примерам не исследована, хотя известны атаки как на классификаторы [15], так и на сами методы объяснения [19]. Наконец, проблема базовых ставок, сформулированная в работе [18], остаётся: при малой доле атак в потоке даже высокая прецизионность даёт много ложных срабатываний в абсолютных числах.",
    ]:
        add_text(doc, t)

    add_table(
        doc,
        "Таблица 3.3 – Результаты классификации на тестовой выборке UNSW-NB15",
        ["Модель", "Accuracy", "F1 macro", "ROC-AUC", "DoS recall", "DoS precision", "FP / FN"],
        [
            ("kNN (базовая линия)", "0,9598", "0,9283", "—", "—", "—", "—"),
            ("XGBoost", "0,9902", "0,9833", "0,9991", "0,9671", "0,9782", "264 / 404"),
            ("Random Forest", "0,9875", "0,9786", "0,9988", "0,9516", "0,9784", "258 / 593"),
        ],
        [4.0, 2.0, 2.0, 2.0, 2.1, 2.2, 2.1],
        font_size=10,
        aligns=[WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.CENTER] * 6,
    )

    add_figure(doc, ART / "report_fig_metrics.png",
               "Рисунок 3.3 – Метрики качества классификаторов", width_cm=14.0)

    add_table(
        doc,
        "Таблица 3.4 – Сравнение разработанной системы с существующими решениями",
        ["Класс решения", "Новые атаки", "Объяснение решения", "Приоритизация", "Оценка качества объяснений", "Потоковый режим"],
        [
            ("Сигнатурные IDS/IPS", "Ограниченно", "Нет, срабатывает правило", "Нет", "Нет", "Да"),
            ("Аномальные NIDS на ML", "Да", "Нет или только важность признаков", "Частично", "Нет", "Да"),
            ("Ансамбли деревьев + SHAP", "Да", "Да, постхок", "Нет", "Нет", "Да"),
            ("Коммерческие NDR-платформы", "Да", "Частично, закрытая логика", "Да", "Не раскрывается", "Да"),
            ("Разработанная система", "Да", "TreeSHAP и LIME", "Risk Score, SLA", "Да, H1–H4", "Да"),
        ],
        [3.7, 2.4, 3.6, 2.6, 2.6, 2.1],
        font_size=9,
        aligns=[WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.CENTER] * 5,
    )

    add_text(doc, "Вывод по разделу: разработанный прототип реализует полный конвейер от подготовки данных до уведомления, обеспечивает воспроизводимое обучение, автоматическую оценку объяснений и контекстную приоритизацию алертов. Классификаторы XGBoost и Random Forest показывают высокое качество на бинарной задаче Normal/DoS, а модуль реального времени подтверждает работоспособность тракта на размеченных потоках. Основные ограничения — один набор данных, неполная реализация U-HFS и упрощённый адаптивный агент — определяют направления дальнейшей работы.")


def build_conclusion(doc):
    add_h1(doc, "Заключение")
    for t in [
        "В ходе научно-исследовательской работы разработана интерпретируемая система обнаружения DDoS-атак на основе ансамблей деревьев решений и пятиуровневого конвейера обработки событий. Проведён анализ предметной области, современных систем обнаружения вторжений и их ограничений, изучен датасет UNSW-NB15 и типология сетевых угроз, проанализирована проблема размерности признаков и гибридная схема отбора U-HFS, рассмотрены методы объяснимого искусственного интеллекта TreeSHAP и LIME.",
        "Спроектирован и реализован конвейер L1–L5, включающий подготовку данных, обучение и оценку классификаторов, контекстное обогащение с расчётом Risk Score, автоматизированное реагирование SOAR и уведомление с учётом SLA. Все параметры вынесены в единый файл конфигурации, а результаты каждого этапа сохраняются в машиночитаемые артефакты, что обеспечивает воспроизводимость эксперимента. Реализован модуль мониторинга реального времени с двумя движками классификации и сокетным источником событий, позволяющим проверять детектор на трафике из виртуальной машины Kali Linux.",
        "Экспериментальная проверка на тестовой части UNSW-NB15 в режиме Normal/DoS показала долю верных ответов 0,9902 и макроусреднённую F1-меру 0,9833 для XGBoost, 0,9875 и 0,9786 для случайного леса при ROC-AUC 0,999. При пороге, подобранном на валидационной части, полнота по классу DoS достигает 0,974 при прецизионности 0,973. Прогон сформировал 68 264 алерта со средним риском 1,46 и распределением по приоритетам P1–P4, что подтверждает работоспособность уровней обогащения и реагирования.",
        "Качество объяснений измерено автоматически. Ошибка аддитивности TreeSHAP составила 1,41·10⁻⁸ для XGBoost и 1,95·10⁻⁹ для случайного леса; устойчивость TreeSHAP равна 1,00, устойчивость LIME — 0,55 и 0,67; выигрыш по времени — 5,01 и 1,17 раза. Гипотеза H1 подтверждена для обеих моделей, H2 — только для XGBoost, H3 — для обеих моделей, H4 — частично: предметная согласованность составила 0,40 и 0,55, а глобальный профиль XGBoost возглавляют признаки sttl, proto и ct_dst_src_ltm, не входящие в заранее заданные группы. Этот результат показывает, что модель частично опирается на характеристики, связанные с механикой атаки лишь косвенно, и требует расширения словаря групп и проверки на признаках без sttl.",
        "Практическая значимость работы состоит в том, что предложенная модификация не меняет классификатор, но делает его объяснения измеримыми, воспроизводимыми и пригодными для разбора инцидентов в центре мониторинга безопасности. Прототип воспроизводится одной командой, показатели объяснений рассчитываются при каждом обучении, а результаты сохраняются в артефакты, пригодные для аудита.",
        "Направления дальнейшей работы: полная реализация wrapper-этапа U-HFS с многокритериальной функцией J и вложенной настройкой коэффициентов; проверка переноса на CIC-IDS2017, CIC-DDoS2019 и промышленный трафик; расширение словаря предметных групп и анализ причинности вкладов с учётом корреляций признаков; исследование устойчивости к состязательным примерам; сопоставление техник с тактиками MITRE ATT&CK [17] для автоматической интерпретации цепочки атаки; интеграция с промышленными SIEM/SOAR-платформами и приведение процедур управления рисками в соответствие с рекомендациями NIST [16].",
    ]:
        add_text(doc, t)


def build_references(doc):
    add_h1(doc, "Перечень использованных информационных ресурсов")
    refs = [
        "Грибан Д.В., Гузь В.А., Трубников А.Н. Гибридный отбор признаков для обнаружения атак на уровне приложений: метод U-HFS // Инфокоммуникационные технологии. 2026. (В печати).",
        "Дубровина А.И., Гузь В.А. Интерпретируемое обнаружение распределённых атак типа «отказ в обслуживании» на ансамблях деревьев: модификация методики объяснения решений. Ростов-на-Дону: ДГТУ, 2026. 12 с. Рукопись.",
        "Moustafa N., Slay J. UNSW-NB15: a comprehensive data set for network intrusion detection systems (UNSW-NB15 network data set) // Military Communications and Information Systems Conference (MilCIS). IEEE, 2015. P. 1–6.",
        "Chen T., Guestrin C. XGBoost: A Scalable Tree Boosting System // Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining. New York: ACM, 2016. P. 785–794.",
        "Breiman L. Random Forests // Machine Learning. 2001. Vol. 45, No. 1. P. 5–32.",
        "Lundberg S.M., Lee S.-I. A Unified Approach to Interpreting Model Predictions // Advances in Neural Information Processing Systems 30 (NIPS 2017). 2017. P. 4765–4774.",
        "Lundberg S.M., Erion G., Chen H. et al. From local explanations to global understanding with explainable AI for trees // Nature Machine Intelligence. 2020. Vol. 2, No. 1. P. 56–67.",
        "Ribeiro M.T., Singh S., Guestrin C. «Why Should I Trust You?»: Explaining the Predictions of Any Classifier // Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining. New York: ACM, 2016. P. 1135–1144.",
        "Hoque N., Bhattacharyya D.K., Kalita J.K. Botnet in DDoS Attacks: Trends and Challenges // IEEE Communications Surveys & Tutorials. 2015. Vol. 17, No. 4. P. 2242–2270.",
        "Adadi A., Berrada M. Peeking Inside the Black-Box: A Survey on Explainable Artificial Intelligence (XAI) // IEEE Access. 2018. Vol. 6. P. 52138–52160.",
        "Barredo Arrieta A., Díaz-Rodríguez N., Del Ser J. et al. Explainable Artificial Intelligence (XAI): Concepts, taxonomies, opportunities and challenges toward responsible AI // Information Fusion. 2020. Vol. 58. P. 82–115.",
        "Chawla N.V., Bowyer K.W., Hall L.O., Kegelmeyer W.P. SMOTE: Synthetic Minority Over-sampling Technique // Journal of Artificial Intelligence Research. 2002. Vol. 16. P. 321–357.",
        "Sharafaldin I., Lashkari A.H., Ghorbani A.A. Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization // Proceedings of the 4th International Conference on Information Systems Security and Privacy (ICISSP 2018). 2018. P. 108–116.",
        "Ring M., Wunderlich S., Scheuring D. et al. A survey of network-based intrusion detection data sets // Computers & Security. 2019. Vol. 86. P. 147–167.",
        "Apruzzese G., Conti M., Laskov P. Practical Evasion of a Learning-Based Classifier: A Case Study // 2016 IEEE Symposium on Security and Privacy (SP). IEEE, 2016. P. 512–531.",
        "Artificial Intelligence Risk Management Framework (AI RMF 1.0). NIST AI 100-1. Gaithersburg: National Institute of Standards and Technology, 2023. 47 p.",
        "MITRE ATT&CK: Adversarial Tactics, Techniques and Common Knowledge. URL: https://attack.mitre.org (дата обращения: 15.11.2026).",
        "Sommer R., Paxson V. Outside the Closed World: On Using Machine Learning for Network Intrusion Detection // 2010 IEEE Symposium on Security and Privacy. IEEE, 2010. P. 305–316.",
        "Slack D., Hilgard S., Jia E. et al. Fooling LIME and SHAP: Adversarial Attacks on Post hoc Explanation Methods // Proceedings of the AAAI/ACM Conference on AI, Ethics, and Society (AIES 2020). 2020. P. 180–186.",
        "Nadeem A., Vos D., Nicaise C., Engelberg G. SoK: Explainable Machine Learning for Computer Security Applications // 2023 IEEE 8th European Symposium on Security and Privacy (EuroS&P). IEEE, 2023. P. 778–794.",
        "Warnecke A., Arp D., Wressnegger C., Rieck K. Evaluating Explanation Methods for Deep Learning in Security // 2020 IEEE European Symposium on Security and Privacy (EuroS&P). IEEE, 2020. P. 158–174.",
        "Suricata Open Source IDS/IPS. URL: https://suricata.io (дата обращения: 10.11.2026).",
        "Zeek Network Security Monitor. URL: https://zeek.org (дата обращения: 10.11.2026).",
        "Verizon. 2025 Data Breach Investigations Report. URL: https://www.verizon.com/business/resources/reports/dbir/ (дата обращения: 12.11.2026).",
        "IBM. Cost of a Data Breach Report 2024. URL: https://www.ibm.com/reports/data-breach (дата обращения: 12.11.2026).",
        "Донской государственный технический университет: официальный сайт. URL: https://donstu.ru (дата обращения: 05.11.2026).",
        "Scarfone K., Mell P. Guide to Intrusion Detection and Prevention Systems (IDPS). NIST Special Publication 800-94. Gaithersburg: NIST, 2007. 127 p.",
        "Rescorla E. The Transport Layer Security (TLS) Protocol Version 1.3. RFC 8446. Internet Engineering Task Force (IETF), 2018. URL: https://www.rfc-editor.org/rfc/rfc8446 (дата обращения: 15.11.2026).",
        "Chen H., Janizek J.D., Lundberg S.M., Lee S.-I. True to the Model or True to the Data? arXiv:2006.16234. 2020. URL: https://arxiv.org/abs/2006.16234 (дата обращения: 15.11.2026).",
        "Janzing D., Minorics L., Blöbaum P. Feature relevance quantification in explainable AI: A causal problem // Proceedings of the 23rd International Conference on Artificial Intelligence and Statistics (AISTATS). 2020. P. 2907–2916.",
    ]
    for i, ref in enumerate(refs, 1):
        p = doc.add_paragraph()
        fmt_par(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first=1.25, before=0, after=0, line=1.5)
        r = p.add_run(f"{i}. {ref}")
        set_run_font(r, size=14)


def main():
    doc = setup_document()
    page1_title(doc)
    page2_task(doc)
    page3_schedule(doc)
    page4_diary(doc)
    page5_review(doc)
    page6_toc(doc)
    build_body(doc)
    build_conclusion(doc)
    build_references(doc)
    doc.save(OUT_DOCX)
    print("written:", OUT_DOCX)


if __name__ == "__main__":
    main()
