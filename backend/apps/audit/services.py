import json
import os
from io import BytesIO
from xml.sax.saxutils import escape

from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

from apps.users.profile_utils import get_user_profile

from .models import AuditRecord

EXPORT_FORMATS = ('xlsx', 'pdf')
EXPORT_COLUMNS = [
    ('id', '记录ID'),
    ('created_at', '操作时间'),
    ('actor', '操作人'),
    ('record_type', '记录类型'),
    ('action_type', '操作类型'),
    ('target', '操作对象'),
    ('summary', '摘要'),
    ('detail', '结构化明细'),
]

RECORD_TYPE_LABELS = {
    AuditRecord.RECORD_TYPE_OPERATION: '操作记录',
    AuditRecord.RECORD_TYPE_RECOMMENDATION: '推荐记录',
}

ACTION_TYPE_LABELS = {
    AuditRecord.ACTION_LOGIN: '登录',
    AuditRecord.ACTION_LOGOUT: '登出',
    AuditRecord.ACTION_TASK_STATUS_CHANGE: '任务状态变更',
    AuditRecord.ACTION_LOG_EXPORT: '日志导出',
    AuditRecord.ACTION_ACCOUNT_CHANGE: '账号变更',
    AuditRecord.ACTION_WORKER_RECOMMENDATION: '工人推荐',
}


def _user_label(user):
    if user is None:
        return ''
    profile = get_user_profile(user)
    name = profile.name if profile else (user.get_full_name() or user.username)
    return f'{name}({user.username})'


def _json_safe(value):
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    return value


def record_event(
    *,
    record_type,
    action_type,
    actor_user=None,
    target_type='',
    target_id=None,
    target_label='',
    summary='',
    detail=None,
):
    return AuditRecord.objects.create(
        actor_user=actor_user,
        record_type=record_type,
        action_type=action_type,
        target_type=target_type,
        target_id=target_id,
        target_label=target_label,
        summary=summary,
        detail=_json_safe(detail or {}),
    )


def log_login(user, *, login_entry='web'):
    user_label = _user_label(user)
    return record_event(
        record_type=AuditRecord.RECORD_TYPE_OPERATION,
        action_type=AuditRecord.ACTION_LOGIN,
        actor_user=user,
        target_type='auth_session',
        target_id=user.id,
        target_label=user_label,
        summary=f'{user_label} 登录系统',
        detail={'entry': login_entry},
    )


def log_logout(user):
    user_label = _user_label(user)
    return record_event(
        record_type=AuditRecord.RECORD_TYPE_OPERATION,
        action_type=AuditRecord.ACTION_LOGOUT,
        actor_user=user,
        target_type='auth_session',
        target_id=user.id,
        target_label=user_label,
        summary=f'{user_label} 退出系统',
        detail={},
    )


def log_task_status_change(actor_user, task, *, from_status, to_status, note=''):
    return record_event(
        record_type=AuditRecord.RECORD_TYPE_OPERATION,
        action_type=AuditRecord.ACTION_TASK_STATUS_CHANGE,
        actor_user=actor_user,
        target_type='task',
        target_id=task.id,
        target_label=f'task#{task.id} {task.pest_type}',
        summary=f'任务 #{task.id} 状态从 {from_status} 变更为 {to_status}',
        detail={
            'task_id': task.id,
            'field_id': task.field_id,
            'field_name': getattr(task.field, 'field_name', ''),
            'pest_type': task.pest_type,
            'from_status': from_status,
            'to_status': to_status,
            'note': note or '',
        },
    )


def log_operation_log_export(actor_user, *, export_format, filters, item_count):
    actor_label = _user_label(actor_user)
    return record_event(
        record_type=AuditRecord.RECORD_TYPE_OPERATION,
        action_type=AuditRecord.ACTION_LOG_EXPORT,
        actor_user=actor_user,
        target_type='log_export',
        target_label=f'{export_format} export',
        summary=f'{actor_label} 导出作业日志 {item_count} 条',
        detail={
            'format': export_format,
            'item_count': item_count,
            'filters': _json_safe(filters),
        },
    )


def log_audit_export(actor_user, *, export_format, filters, item_count):
    actor_label = _user_label(actor_user)
    return record_event(
        record_type=AuditRecord.RECORD_TYPE_OPERATION,
        action_type=AuditRecord.ACTION_LOG_EXPORT,
        actor_user=actor_user,
        target_type='audit_record_export',
        target_label=f'{export_format} export',
        summary=f'{actor_label} 导出审计记录 {item_count} 条',
        detail={
            'format': export_format,
            'item_count': item_count,
            'filters': _json_safe(filters),
        },
    )


def log_account_change(actor_user, target_user, *, change_kind, detail=None):
    actor_label = _user_label(actor_user)
    return record_event(
        record_type=AuditRecord.RECORD_TYPE_OPERATION,
        action_type=AuditRecord.ACTION_ACCOUNT_CHANGE,
        actor_user=actor_user,
        target_type='user',
        target_id=target_user.id,
        target_label=_user_label(target_user),
        summary=f'{actor_label} 执行账号变更: {change_kind}',
        detail={
            'change_kind': change_kind,
            'target_user_id': target_user.id,
            'target_username': target_user.username,
            **(detail or {}),
        },
    )


def log_worker_recommendation(
    actor_user,
    *,
    field,
    pest_type,
    recommended,
    workers,
    total,
    task_id=None,
):
    actor_label = _user_label(actor_user)
    return record_event(
        record_type=AuditRecord.RECORD_TYPE_RECOMMENDATION,
        action_type=AuditRecord.ACTION_WORKER_RECOMMENDATION,
        actor_user=actor_user,
        target_type='field',
        target_id=field.id,
        target_label=field.field_name,
        summary=f'{actor_label} 查询工人推荐，共返回 {total} 人',
        detail={
            'field_id': field.id,
            'field_name': field.field_name,
            'pest_type': pest_type or '',
            'task_id': task_id,
            'recommended': recommended,
            'workers': workers,
            'total': total,
        },
    )


def _filename(ext):
    return f"audit_records_{timezone.now().strftime('%Y%m%d_%H%M%S')}.{ext}"


def _register_pdf_font():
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


def _record_rows(queryset):
    rows = []
    for record in queryset.select_related('actor_user', 'actor_user__profile').order_by('-created_at', '-id'):
        created_at = ''
        if record.created_at:
            created_at = timezone.localtime(record.created_at).strftime('%Y-%m-%d %H:%M:%S')

        rows.append([
            record.id,
            created_at,
            _user_label(record.actor_user) if record.actor_user_id else '',
            RECORD_TYPE_LABELS.get(record.record_type, record.record_type),
            ACTION_TYPE_LABELS.get(record.action_type, record.action_type),
            record.target_label or record.target_type or '',
            record.summary,
            json.dumps(_json_safe(record.detail or {}), ensure_ascii=False),
        ])
    return rows


def export_audit_records_excel(queryset, filename=None):
    if filename is None:
        filename = _filename('xlsx')

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = '审计记录'
    worksheet.append([label for _, label in EXPORT_COLUMNS])

    header_fill = PatternFill(
        start_color='B4C7DC',
        end_color='B4C7DC',
        fill_type='solid',
    )
    for cell in worksheet[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center', vertical='center')

    for row in _record_rows(queryset):
        worksheet.append(row)

    for column in worksheet.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            max_length = max(max_length, len(str(cell.value or '')))
        worksheet.column_dimensions[column_letter].width = min(max_length + 2, 60)

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)

    response = HttpResponse(
        buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def export_audit_records_pdf(queryset, filename=None):
    if filename is None:
        filename = _filename('pdf')

    font_name = _register_pdf_font()
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=20,
        leftMargin=20,
        topMargin=20,
        bottomMargin=20,
    )

    normal_style = ParagraphStyle(
        'ChineseNormal',
        fontName=font_name,
        fontSize=8,
        leading=11,
    )
    header_style = ParagraphStyle(
        'ChineseHeader',
        fontName=font_name,
        fontSize=9,
        leading=12,
        alignment=1,
    )

    data = [[Paragraph(label, header_style) for _, label in EXPORT_COLUMNS]]
    for row in _record_rows(queryset):
        data.append([Paragraph(escape(str(cell)[:500]), normal_style) for cell in row])

    if len(data) == 1:
        data.append([''] * len(EXPORT_COLUMNS))

    table = Table(
        data,
        repeatRows=1,
        colWidths=[40, 100, 90, 65, 80, 110, 180, 260],
    )
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1b5e35')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, -1), font_name),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f5f7fa')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))

    doc.build([table])
    buffer.seek(0)

    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
