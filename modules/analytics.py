"""
RecruitFlow — Analytics Module
Handles: overview KPIs, pipeline funnel, position stats
"""
from flask import Blueprint
from database import query, ok, err
from modules.auth import require_auth, require_role, get_department_filter
from modules.constants import STAGE_LABELS

analytics_bp = Blueprint('analytics', __name__)

def _dept_where():
    """Returns (where_clause, params) for department filtering."""
    _, val = get_department_filter()
    if val:
        return "department_id=?", (val,)
    return None, ()

def _apply_dept(base_sql, dw, dp):
    if dw:
        if 'WHERE' in base_sql.upper():
            return base_sql + f" AND {dw}", dp
        return base_sql + f" WHERE {dw}", dp
    return base_sql, dp

@analytics_bp.route('/api/analytics/overview', methods=['GET'])
@require_auth
def overview():
    dw, dp = _dept_where()
    from datetime import datetime, timedelta

    def q(sql, params=()):
        s, p = _apply_dept(sql, dw, dp)
        return query(s, p + params if p else params, one=True)

    total    = q("SELECT COUNT(*) c FROM candidates")['c']
    active   = q("SELECT COUNT(*) c FROM candidates WHERE stage NOT IN ('offer','rejected')")['c']
    hired    = q("SELECT COUNT(*) c FROM candidates WHERE stage='offer'")['c']
    avg_days = q("SELECT AVG(days) c FROM candidates")['c'] or 0
    conv     = round((hired / total * 100) if total else 0, 1)
    pending  = query("SELECT COUNT(*) c FROM notifications WHERE sent=0", one=True)['c']
    by_stage = query(*_apply_dept("SELECT stage, COUNT(*) n FROM candidates GROUP BY stage", dw, dp))
    by_source= query(*_apply_dept("SELECT source, COUNT(*) n FROM candidates GROUP BY source", dw, dp))

    six_months_ago = (datetime.utcnow() - timedelta(days=180)).strftime('%Y-%m')
    raw_sql, raw_params = _apply_dept(
        "SELECT strftime('%Y-%m', created_at) mon, COUNT(*) n FROM candidates WHERE created_at >= ? GROUP BY mon ORDER BY mon DESC",
        dw, dp)
    raw_months = query(raw_sql, raw_params + (six_months_ago,))
    raw_map = {r['mon']: r['n'] for r in raw_months}
    by_month = []
    dt = datetime.utcnow()
    for _ in range(6):
        key = dt.strftime('%Y-%m')
        by_month.append({'mon': key, 'n': raw_map.get(key, 0)})
        dt -= timedelta(days=31)
        dt = dt.replace(day=1)
    return ok({
        'total': total, 'active': active, 'hired': hired,
        'avg_days': round(avg_days, 1), 'conv_rate': conv,
        'pending_notifs': pending,
        'by_stage': by_stage, 'by_source': by_source, 'by_month': by_month
    })

@analytics_bp.route('/api/analytics/pipeline', methods=['GET'])
@require_auth
def pipeline():
    dw, dp = _dept_where()
    sql = f"""
        SELECT
            SUM(CASE WHEN stage='applied' THEN 1 ELSE 0 END) as applied,
            SUM(CASE WHEN stage='screening' THEN 1 ELSE 0 END) as screening,
            SUM(CASE WHEN stage='phone' THEN 1 ELSE 0 END) as phone,
            SUM(CASE WHEN stage='first' THEN 1 ELSE 0 END) as first,
            SUM(CASE WHEN stage='second' THEN 1 ELSE 0 END) as second,
            SUM(CASE WHEN stage='third' THEN 1 ELSE 0 END) as third,
            SUM(CASE WHEN stage='offer' THEN 1 ELSE 0 END) as offer
        FROM candidates
    """
    sql, params = _apply_dept(sql, dw, dp)
    result = query(sql, params, one=True)
    funnel = [
        {'stage': 'applied',   'n': result['applied']   or 0},
        {'stage': 'screening', 'n': result['screening'] or 0},
        {'stage': 'phone',     'n': result['phone']     or 0},
        {'stage': 'first',     'n': result['first']     or 0},
        {'stage': 'second',    'n': result['second']    or 0},
        {'stage': 'third',     'n': result['third']     or 0},
        {'stage': 'offer',     'n': result['offer']     or 0},
    ]
    top_sql = """
        SELECT name, job_title,
               (score_comm + score_tech + score_fit) / 3.0 avg_score,
               stage, days
        FROM candidates
        WHERE (score_comm > 0 OR score_tech > 0 OR score_fit > 0)
    """
    top_sql, top_params = _apply_dept(top_sql, dw, dp)
    top_sql += " ORDER BY avg_score DESC LIMIT 5"
    top = query(top_sql, top_params)
    return ok({'funnel': funnel, 'top_candidates': top})

@analytics_bp.route('/api/analytics/positions', methods=['GET'])
@require_auth
def positions():
    dw, dp = _dept_where()
    sql = """
        SELECT job_title,
               COUNT(*) applied,
               SUM(CASE WHEN stage='offer' THEN 1 ELSE 0 END) hired,
               AVG(days) avg_days
        FROM candidates
        GROUP BY job_title
        ORDER BY job_title
    """
    sql, params = _apply_dept(sql, dw, dp)
    rows = query(sql, params)
    return ok(rows)

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from flask import Response
import io
from datetime import datetime

@analytics_bp.route('/api/analytics/export/pdf', methods=['GET'])
@require_auth
def export_analytics_pdf():
    """Export Analytics report as PDF"""
    dw, dp = _dept_where()
    total    = query(*_apply_dept("SELECT COUNT(*) c FROM candidates", dw, dp), one=True)['c']
    hired    = query(*_apply_dept("SELECT COUNT(*) c FROM candidates WHERE stage='offer'", dw, dp), one=True)['c']
    by_stage = query(*_apply_dept("SELECT stage, COUNT(*) n FROM candidates GROUP BY stage ORDER BY n DESC", dw, dp))
    
    # Build PDF
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=30, leftMargin=30,
                            topMargin=30, bottomMargin=30)
    styles = getSampleStyleSheet()
    story  = []
    
    # Title
    story.append(Paragraph("RecruitFlow — Analytics Report", styles['Title']))
    story.append(Paragraph(f"Report Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles['Normal']))
    story.append(Spacer(1, 20))
    
    # Executive Summary
    story.append(Paragraph("Executive Summary", styles['Heading2']))
    kpi_data = [
        ['KPI Indicator', 'Value'],
        ['Total Candidates', str(total)],
        ['Hired Candidates', str(hired)],
        ['Conversion Rate', f"{round(hired/total*100, 1) if total else 0}%"],
    ]
    kpi_table = Table(kpi_data, colWidths=[250, 250])
    kpi_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1a3a7a')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f7f8fc')]),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 20))
    
    # Stage distribution table
    story.append(Paragraph("Candidates Distribution by Stage", styles['Heading2']))
    stage_data = [['Stage', 'Count', 'Percentage']]
    for s in by_stage:
        pct = round(s['n']/total*100, 1) if total else 0
        stage_data.append([STAGE_LABELS.get(s['stage'], s['stage']), str(s['n']), f"{pct}%"])
    
    stage_table = Table(stage_data, colWidths=[200, 150, 150])
    stage_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1a3a7a')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f0f2f8')]),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    ]))
    story.append(stage_table)
    
    doc.build(story)
    buffer.seek(0)
    
    filename = f"recruitflow_analytics_{datetime.now().strftime('%Y%m%d')}.pdf"
    return Response(
        buffer.getvalue(),
        mimetype='application/pdf',
        headers={'Content-Disposition': f'attachment;filename={filename}'}
    )

@analytics_bp.route('/api/backup/create', methods=['POST'])
@require_role('admin')
def manual_backup():
    """Create a manual database backup"""
    try:
        from modules.backup import create_backup
        result = create_backup()
        if result.get('success'):
            return ok(result)
        return err(result.get('error', 'Backup failed'))
    except Exception as e:
        return err(str(e))
