import os
from io import BytesIO

from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..models import Log


# 导出列定义：(数据字段, 中文表头)
EXPORT_COLUMNS = [
    ('log_id', '日志ID'),
    ('field_name', '地块'),
    ('pest_type', '虫害类型'),
    ('worker_name', '作业工人'),
    ('drug_used', '使用药剂'),
    ('dosage_actual', '实际用量'),
    ('operation_time', '作业时间'),
    ('note', '备注'),
]


def build_log_queryset(validated_params):
    """根据已校验的查询参数构建 Log QuerySet（复用 LogListView 筛选逻辑）。"""
    from ..serializers import LogQuerySerializer

    queryset = Log.objects.select_related('field', 'worker', 'task').all()

    start_date = validated_params.get('start_date')
    end_date = validated_params.get('end_date')
    if start_date:
        queryset = queryset.filter(
            operation_time__gte=LogQuerySerializer.operation_time_start(start_date),
        )
    if end_date:
        queryset = queryset.filter(
            operation_time__lte=LogQuerySerializer.operation_time_end(end_date),
        )

    field_id = validated_params.get('field_id')
    if field_id:
        queryset = queryset.filter(field_id=field_id)

    worker_id = validated_params.get('worker_id')
    if worker_id:
        queryset = queryset.filter(worker_id=worker_id)

    pest_type = validated_params.get('pest_type')
    if pest_type:
        queryset = queryset.filter(pest_type__icontains=pest_type)

    return queryset


def _log_rows(queryset):
    """将 QuerySet 转换为二维列表（按 operation_time 倒序）。"""
    rows = []
    for log in queryset.order_by('-operation_time'):
        operation_time = ''
        if log.operation_time:
            operation_time = timezone.localtime(log.operation_time).strftime('%Y-%m-%d %H:%M:%S')
        rows.append([
            log.id,
            log.field.field_name if log.field else '',
            log.pest_type or '',
            log.worker_name or (log.worker.name if log.worker else ''),
            log.drug_used or '',
            log.dosage_actual or '',
            operation_time,
            log.note or '',
        ])
    return rows


def export_logs_excel(queryset, filename=None):
    """将日志 QuerySet 导出为 Excel（.xlsx）文件。"""
    if filename is None:
        filename = f"logs_{timezone.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

    rows = _log_rows(queryset)
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = '作业日志'

    headers = [col[1] for col in EXPORT_COLUMNS]
    worksheet.append(headers)

    header_fill = PatternFill(
        start_color='B4C7DC',
        end_color='B4C7DC',
        fill_type='solid',
    )
    for cell in worksheet[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center', vertical='center')

    for row in rows:
        worksheet.append(row)

    # 自适应列宽（上限 50）
    for column in worksheet.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                length = len(str(cell.value))
                if length > max_length:
                    max_length = length
            except Exception:
                pass
        worksheet.column_dimensions[column_letter].width = min(max_length + 2, 50)

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)

    response = HttpResponse(
        buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def _register_pdf_font():
    """尝试注册系统自带中文字体；找不到则回退 Helvetica。"""
    candidates = [
        ('C:/Windows/Fonts/simhei.ttf', 'SimHei'),
        ('C:/Windows/Fonts/simsun.ttc', 'SimSun'),
        ('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc', 'WenQuanYiZenHei'),
        ('/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc', 'NotoSansCJK'),
    ]
    for path, name in candidates:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont(name, path))
                return name
            except Exception:
                continue
    return 'Helvetica'


def export_logs_pdf(queryset, filename=None):
    """将日志 QuerySet 导出为 PDF 文件。"""
    if filename is None:
        filename = f"logs_{timezone.now().strftime('%Y%m%d_%H%M%S')}.pdf"

    font_name = _register_pdf_font()
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )

    styles = getSampleStyleSheet()
    chinese_style = ParagraphStyle(
        'ChineseNormal',
        parent=styles['Normal'],
        fontName=font_name,
        fontSize=9,
        leading=12,
    )
    title_style = ParagraphStyle(
        'ChineseTitle',
        parent=styles['Title'],
        fontName=font_name,
        fontSize=16,
        leading=20,
        alignment=1,
    )

    elements = [
        Paragraph('作业日志导出', title_style),
        Spacer(1, 0.5 * cm),
    ]

    headers = [col[1] for col in EXPORT_COLUMNS]
    data = [headers]
    for row in _log_rows(queryset):
        data.append([Paragraph(str(cell), chinese_style) for cell in row])

    if len(data) == 1:
        # 空数据时仍保留表头 + 一行空行，避免表格异常
        data.append([''] * len(headers))

    table = Table(
        data,
        repeatRows=1,
        colWidths=[1.2 * cm, 2.2 * cm, 1.8 * cm, 1.5 * cm, 2.0 * cm, 2.0 * cm, 2.6 * cm, 2.2 * cm],
    )
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#B4C7DC')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('FONTNAME', (0, 0), (-1, 0), font_name),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('FONTNAME', (0, 1), (-1, -1), font_name),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
    ]))

    elements.append(table)
    doc.build(elements)

    buffer.seek(0)
    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
