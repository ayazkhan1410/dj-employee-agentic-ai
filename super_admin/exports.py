"""Download the active selection or the full filtered queryset, never auth secrets."""

import csv
from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape

from django.contrib import admin
from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate

from .activity import EXPORT, record

FIELDS = {
    "auth.user": (
        "id username first_name last_name email is_active "
        "is_staff is_superuser date_joined last_login"
    ),
    "auth.group": "id name",
    "orders.category": "id name description created_at",
    "orders.product": "id name category description price in_stock created_at",
    "orders.order": (
        "id user status total_amount carrier tracking_number "
        "shipping_address customer_phone created_at"
    ),
    "orders.orderitem": "id order product quantity price created_at",
    "orders.refundrequest": "id order status reason created_at",
    "support.conversation": "id user order title created_at",
    "support.message": "id conversation role content created_at",
    "support.agentlog": "id conversation event_type content created_at",
}

FORMATS = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


def value(obj, field):
    raw = field.value_from_object(obj)
    if raw is None:
        return ""
    if field.choices:
        return getattr(obj, f"get_{field.name}_display")()
    if isinstance(raw, datetime):
        return timezone.localtime(raw).strftime("%Y-%m-%d %H:%M:%S")
    return ILLEGAL_CHARACTERS_RE.sub("", raw) if isinstance(raw, str) else raw


def rows(queryset):
    fields = [
        queryset.model._meta.get_field(name)
        for name in FIELDS[queryset.model._meta.label_lower].split()
    ]
    yield [field.verbose_name.title() + (" ID" if field.is_relation else "") for field in fields]
    for obj in queryset.iterator(chunk_size=500):
        yield [value(obj, field) for field in fields]


def csv_value(cell):
    if isinstance(cell, str) and cell.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + cell
    return cell


def write_csv(response, data):
    response.write("\ufeff")
    writer = csv.writer(response)
    for row in data:
        writer.writerow(map(csv_value, row))


def write_excel(response, data):
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Records")
    sheet.freeze_panes = "A2"
    for row in data:
        cells = []
        for value in row:
            cell = WriteOnlyCell(sheet, value=value)
            if isinstance(value, str):
                cell.data_type = "s"
            cells.append(cell)
        sheet.append(cells)
    workbook.save(response)


def write_pdf(response, data, title):
    pdfmetrics.registerFont(TTFont("Vera", "Vera.ttf"))
    style = ParagraphStyle("cell", fontName="Vera", fontSize=8, leading=11)
    header = ParagraphStyle("header", parent=style, textColor=colors.white)
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=landscape(A4),
        title=title,
        leftMargin=26,
        rightMargin=26,
        topMargin=32,
        bottomMargin=32,
    )
    labels = next(data)
    table = [[Paragraph(escape(label), header) for label in labels]]
    for row in data:
        table.append([Paragraph(escape(str(cell)).replace("\n", "<br/>"), style) for cell in row])
    weights = [3 if key in {"Content", "Reason", "Description", "Title"} else 1 for key in labels]
    report = LongTable(
        table,
        repeatRows=1,
        splitInRow=1,
        colWidths=[(document.width - 12) * w / sum(weights) for w in weights],
        style=[
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#10685f")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f6")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ],
    )
    document.build([Paragraph(title, ParagraphStyle("title", fontSize=15, spaceAfter=16)), report])
    response.write(output.getvalue())


def download(request, queryset, fmt):
    opts = queryset.model._meta
    response = HttpResponse(content_type=FORMATS[fmt])
    response["Content-Disposition"] = f'attachment; filename="{opts.model_name}-records.{fmt}"'
    data = rows(queryset)
    if fmt == "pdf":
        write_pdf(response, data, str(opts.verbose_name_plural).title())
    elif fmt == "xlsx":
        write_excel(response, data)
    else:
        write_csv(response, data)
    record(request.user, EXPORT, f"{opts.verbose_name_plural} · {fmt.upper()}")
    return response


@admin.action(permissions=["view"], description="Export selected to CSV")
def export_csv(modeladmin, request, queryset):
    return download(request, queryset, "csv")


@admin.action(permissions=["view"], description="Export selected to Excel")
def export_excel(modeladmin, request, queryset):
    return download(request, queryset, "xlsx")


@admin.action(permissions=["view"], description="Export selected to PDF")
def export_pdf(modeladmin, request, queryset):
    return download(request, queryset, "pdf")
