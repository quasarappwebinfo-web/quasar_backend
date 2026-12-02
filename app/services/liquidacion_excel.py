"""Nómina de asistencia con el formato de la planilla del cliente."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XlImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from PIL import Image as PilImage
from sqlalchemy.orm import Session, joinedload

from app.models import Obra, ObraDailyAttendance, Worker

MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)
DIAS = ("lu", "Ma", "Mi", "Ju", "vi", "sa", "dom")

TITLE = "BDD7EE"
HEADER = "BDD7EE"
ORANGE = "F8CBAD"
BLUE = "9DC3E6"
PINK = "FFCCFF"
YELLOW = "FFE699"
NAME_BLUE = "9DC3E6"
WHITE = "FFFFFF"
FOOT_YELLOW = "FFFF00"
FOOT_PINK = "FF99CC"
FOOT_GREEN = "70AD47"

_LOGO = Path(__file__).resolve().parents[1] / "assets" / "quasar-logo.png"
_THIN = Border(
    left=Side(style="thin", color="000000"),
    right=Side(style="thin", color="000000"),
    top=Side(style="thin", color="000000"),
    bottom=Side(style="thin", color="000000"),
)
_MONEY = '"$ "#,##0'
_PLAIN = "#,##0"
_DAY = "0.0"
_FONT = Font(name="Calibri", size=11, color="000000")
_FONT_B = Font(name="Calibri", size=11, bold=True, color="000000")
_FONT_TITLE = Font(name="Calibri", size=16, bold=True, color="000000")
_FONT_TOTAL = Font(name="Calibri", size=12, bold=True, color="FFFFFF")


def _logo_png() -> Optional[str]:
    if not _LOGO.is_file():
        return None
    image = PilImage.open(_LOGO).convert("RGBA")
    pixels = []
    for red, green, blue, alpha in image.getdata():
        if red < 28 and green < 28 and blue < 28:
            pixels.append((red, green, blue, 0))
        else:
            pixels.append((red, green, blue, alpha))
    image.putdata(pixels)
    box = image.getbbox()
    if box:
        image = image.crop(box)
    target = Path("/tmp/quasar-logo-excel.png")
    image.save(target, format="PNG")
    return str(target)


def _fill(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=color)


def _put(
    ws: Worksheet,
    row: int,
    col: int,
    value,
    *,
    fill: str = WHITE,
    font: Font = _FONT,
    align: str = "center",
    fmt: Optional[str] = None,
) -> None:
    cell = ws.cell(row, col, value)
    cell.fill = _fill(fill)
    cell.font = font
    cell.alignment = Alignment(horizontal=align, vertical="center", wrap_text=True)
    cell.border = _THIN
    if fmt:
        cell.number_format = fmt


def _merge(
    ws: Worksheet,
    row: int,
    start: int,
    end: int,
    value,
    *,
    fill: str,
    font: Font,
    align: str = "center",
) -> None:
    for col in range(start, end + 1):
        _put(ws, row, col, value if col == start else None, fill=fill, font=font, align=align)
    if end > start:
        ws.merge_cells(start_row=row, start_column=start, end_row=row, end_column=end)


def _weeks(date_from: date, date_to: date) -> List[List[date]]:
    days: List[date] = []
    cursor = date_from
    while cursor <= date_to:
        days.append(cursor)
        cursor += timedelta(days=1)
    return [days[index : index + 7] for index in range(0, len(days), 7)]


def _titulo(date_from: date, date_to: date, obra_name: Optional[str]) -> str:
    if date_from.year == date_to.year and date_from.month == date_to.month:
        cuando = (
            f"DEL {date_from.day} AL {date_to.day} DE "
            f"{MESES[date_from.month - 1].upper()} {date_from.year}"
        )
    else:
        cuando = (
            f"DEL {date_from.day} DE {MESES[date_from.month - 1].upper()} "
            f"AL {date_to.day} DE {MESES[date_to.month - 1].upper()} {date_to.year}"
        )
    title = f"NOMINA DE TRABAJADORES  {cuando}"
    if obra_name:
        return f"{title}  ·  {obra_name.upper()}"
    return title


def _display_name(item: dict) -> str:
    if item["position"]:
        return f"{item['name']} ({item['position']})"
    return item["name"]


def _money(rate: Optional[float], days: float) -> Optional[int]:
    if rate is None:
        return None
    return int(round(rate * days))


def _date_fill(day: date, plain: str) -> str:
    if day.weekday() == 6:
        return BLUE
    if day.weekday() == 5:
        return YELLOW
    return plain


def build_liquidacion_xlsx(
    db: Session,
    *,
    date_from: date,
    date_to: date,
    obra_id: Optional[int] = None,
) -> bytes:
    if date_to < date_from:
        raise ValueError("La fecha final no puede ser anterior a la inicial.")
    if (date_to - date_from).days > 400:
        raise ValueError("El periodo no puede superar 400 días.")

    obra_name = None
    if obra_id is not None:
        obra = db.query(Obra).filter(Obra.id == obra_id).first()
        if not obra:
            raise ValueError(f"No existe la obra {obra_id}.")
        obra_name = obra.name

    query = (
        db.query(ObraDailyAttendance)
        .options(
            joinedload(ObraDailyAttendance.worker).joinedload(Worker.person),
            joinedload(ObraDailyAttendance.worker).joinedload(Worker.worker_position),
        )
        .filter(
            ObraDailyAttendance.removed_at.is_(None),
            ObraDailyAttendance.work_date >= date_from,
            ObraDailyAttendance.work_date <= date_to,
        )
        .order_by(ObraDailyAttendance.work_date.asc(), ObraDailyAttendance.id.asc())
    )
    if obra_id is not None:
        query = query.filter(ObraDailyAttendance.obra_id == obra_id)
    attendance = query.all()

    people: Dict[int, dict] = {}
    for row in attendance:
        worker = row.worker
        person = worker.person if worker else None
        bucket = people.get(row.worker_id)
        if bucket is None:
            rate = worker.daily_rate if worker and worker.daily_rate is not None else None
            bucket = {
                "name": person.name if person and person.name else f"Trabajador #{row.worker_id}",
                "position": (
                    worker.worker_position.name
                    if worker and worker.worker_position and worker.worker_position.name
                    else ""
                ),
                "rate": float(rate) if isinstance(rate, (int, float, Decimal)) else None,
                "dates": set(),
            }
            people[row.worker_id] = bucket
        bucket["dates"].add(row.work_date)

    order = sorted(people, key=lambda worker_id: people[worker_id]["name"].lower())
    weeks = _weeks(date_from, date_to)
    width = max(max(2 + len(week) + 3 for week in weeks), 11)

    book = Workbook()
    sheet = book.active
    sheet.title = "Nómina"

    for col in range(1, width + 1):
        if col == 1:
            size = 5
        elif col == 2:
            size = 32
        elif col >= width - 1:
            size = 16
        elif col == width - 2:
            size = 15
        else:
            size = 13
        sheet.column_dimensions[get_column_letter(col)].width = size

    for row in range(1, 4):
        sheet.row_dimensions[row].height = 22
        for col in range(1, width + 1):
            _put(sheet, row, col, None, fill=WHITE if col <= 2 else TITLE, font=_FONT_B)
    sheet.merge_cells(start_row=1, start_column=1, end_row=3, end_column=2)
    sheet.merge_cells(start_row=1, start_column=3, end_row=3, end_column=width)
    title = sheet.cell(1, 3, _titulo(date_from, date_to, obra_name))
    title.font = _FONT_TITLE
    title.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    title.fill = _fill(TITLE)
    logo = _logo_png()
    if logo is not None:
        picture = XlImage(logo)
        picture.height = 60
        picture.width = 168
        picture.anchor = "A1"
        sheet.add_image(picture)

    cursor = 4
    week_pay: Dict[int, int] = {worker_id: 0 for worker_id in order}
    missing_rate: set[int] = set()

    for week_index, week in enumerate(weeks):
        header_color = HEADER if week_index == 0 else ORANGE
        days_label = "DIAS" if week_index == 0 else "TOTAL"
        rate_sub = "DIA" if week_index == 0 else "DIAS"
        count_sub = None if week_index == 0 else "DIAS"
        sheet.row_dimensions[cursor].height = 20
        _merge(sheet, cursor, 1, 2, "PERSONAL", fill=header_color, font=_FONT_B)
        for offset, day in enumerate(week):
            _put(
                sheet,
                cursor,
                3 + offset,
                day.day,
                fill=_date_fill(day, header_color),
                font=_FONT_B,
            )
        tail = 3 + len(week)
        _put(
            sheet,
            cursor,
            tail,
            days_label,
            fill=BLUE if week_index == 0 else header_color,
            font=_FONT_B,
        )
        _put(sheet, cursor, tail + 1, "VALOR", fill=WHITE, font=_FONT_B)
        _put(sheet, cursor, tail + 2, "VALOR", fill=WHITE, font=_FONT_B)
        cursor += 1

        sheet.row_dimensions[cursor].height = 18
        _merge(sheet, cursor, 1, 2, "NOMBRES Y APELLIDOS", fill=WHITE, font=_FONT_B)
        for offset, day in enumerate(week):
            _put(
                sheet,
                cursor,
                3 + offset,
                DIAS[day.weekday()],
                fill=_date_fill(day, WHITE),
                font=_FONT_B,
            )
        _put(sheet, cursor, tail, count_sub, fill=BLUE, font=_FONT_B)
        _put(sheet, cursor, tail + 1, rate_sub, fill=WHITE, font=_FONT_B)
        _put(sheet, cursor, tail + 2, None, fill=WHITE, font=_FONT_B)
        cursor += 1

        if not order:
            _merge(
                sheet,
                cursor,
                1,
                tail + 2,
                "Sin asistencias en este periodo",
                fill=WHITE,
                font=_FONT,
                align="left",
            )
            sheet.row_dimensions[cursor].height = 20
            cursor += 1
            continue

        for index, worker_id in enumerate(order, start=1):
            item = people[worker_id]
            marks = [1.0 if day in item["dates"] else 0.0 for day in week]
            worked = sum(marks)
            amount = _money(item["rate"], worked)
            if item["rate"] is None and worked:
                missing_rate.add(worker_id)
            if amount is not None:
                week_pay[worker_id] += amount
            sheet.row_dimensions[cursor].height = 18
            _put(sheet, cursor, 1, index, fill=PINK, font=_FONT)
            _put(sheet, cursor, 2, _display_name(item), fill=PINK, font=_FONT, align="left")
            for offset, (day, mark) in enumerate(zip(week, marks)):
                tone = BLUE if day.weekday() == 6 else YELLOW
                _put(sheet, cursor, 3 + offset, mark, fill=tone, font=_FONT, fmt=_DAY)
            _put(sheet, cursor, tail, worked, fill=BLUE, font=_FONT_B, fmt=_DAY)
            _put(
                sheet,
                cursor,
                tail + 1,
                item["rate"] if item["rate"] is not None else "—",
                fill=WHITE,
                font=_FONT,
                align="right",
                fmt=_MONEY if item["rate"] is not None else None,
            )
            _put(
                sheet,
                cursor,
                tail + 2,
                amount if amount is not None else "—",
                fill=WHITE,
                font=_FONT_B,
                align="right",
                fmt=_MONEY if amount is not None else None,
            )
            cursor += 1

    summary_labels = (
        "TOTAL SEMANA",
        "ADICIONALES",
        "TOTAL",
        "H.E",
        "VALOR",
        "TOTAL EX",
        "TOTAL QUINCENA",
        "DESCUENTOS",
        "A PAGAR TOTAL",
    )
    sheet.row_dimensions[cursor].height = 36
    _merge(sheet, cursor, 1, 2, "PERSONAL", fill=HEADER, font=_FONT_B)
    for offset, label in enumerate(summary_labels[:-1]):
        _put(sheet, cursor, 3 + offset, label, fill=HEADER, font=_FONT_B)
    pay_col = 3 + len(summary_labels) - 1
    _merge(sheet, cursor, pay_col, width, summary_labels[-1], fill=HEADER, font=_FONT_B)
    cursor += 1

    gross = 0
    net = 0
    for index, worker_id in enumerate(order, start=1):
        item = people[worker_id]
        semana = week_pay[worker_id] if item["rate"] is not None else None
        if semana is not None:
            gross += semana
            net += semana
        sheet.row_dimensions[cursor].height = 18
        _put(sheet, cursor, 1, index, fill=NAME_BLUE, font=_FONT)
        _put(sheet, cursor, 2, _display_name(item), fill=NAME_BLUE, font=_FONT, align="left")
        shown = semana if semana is not None else "—"
        values: Sequence = (shown, "$", shown, "$", "$", "$ -", shown, "$", shown)
        for offset, value in enumerate(values[:-1]):
            money = isinstance(value, (int, float))
            _put(
                sheet,
                cursor,
                3 + offset,
                value,
                fill=WHITE,
                font=_FONT_B if money else _FONT,
                align="right" if money else "left",
                fmt=_MONEY if money else None,
            )
        _merge(
            sheet,
            cursor,
            pay_col,
            width,
            shown,
            fill=WHITE,
            font=_FONT_B,
            align="right",
        )
        if isinstance(shown, (int, float)):
            sheet.cell(cursor, pay_col).number_format = _MONEY
        cursor += 1

    cursor += 1
    sheet.row_dimensions[cursor].height = 22
    _merge(
        sheet,
        cursor,
        2,
        4,
        "Nomina con Descuentos:",
        fill=FOOT_YELLOW,
        font=_FONT_B,
        align="right",
    )
    _put(sheet, cursor, 5, "$", fill=FOOT_YELLOW, font=_FONT_B, align="center")
    _put(
        sheet,
        cursor,
        6,
        net,
        fill=FOOT_PINK,
        font=Font(name="Calibri", size=12, bold=True, color="000000"),
        align="center",
        fmt=_PLAIN,
    )
    _put(sheet, cursor, width - 2, "TOTAL:", fill=FOOT_GREEN, font=_FONT_TOTAL, align="center")
    _put(sheet, cursor, width - 1, "$", fill=FOOT_GREEN, font=_FONT_TOTAL, align="center")
    _put(sheet, cursor, width, gross, fill=FOOT_GREEN, font=_FONT_TOTAL, align="center", fmt=_PLAIN)

    if missing_rate:
        note = sheet.cell(
            cursor + 2,
            2,
            "Quien no tiene valor día en RRHH aparece con «—» y no entra en el total.",
        )
        note.font = Font(name="Calibri", size=10, italic=True, color="9A3412")

    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToPage = True
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 1
    sheet.page_setup.paperSize = sheet.PAPERSIZE_TABLOID
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.horizontalCentered = True
    sheet.page_margins.left = 0.4
    sheet.page_margins.right = 0.4
    sheet.page_margins.top = 0.4
    sheet.page_margins.bottom = 0.4
    sheet.sheet_view.showGridLines = True
    sheet.sheet_view.zoomScale = 110
    sheet.page_setup.horizontalCentered = True
    sheet.print_options.horizontalCentered = True
    sheet.sheet_properties.tabColor = HEADER
    sheet.oddFooter.center.text = "Nómina de trabajadores  ·  página &P de &N"
    book.properties.title = "Nómina de trabajadores"
    book.properties.creator = "Quasar"

    output = BytesIO()
    book.save(output)
    return output.getvalue()
