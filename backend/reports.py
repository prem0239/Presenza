"""Actual attendance outcomes only. Never infer an absence from a missing mark."""
import csv
import io
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query, Request, Response
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
import xlsxwriter

from .core import now, require
from .identity import access
from .school import visible

router = APIRouter(prefix="/api")


def metrics(attended, total, target, future=0, missed=0):
    require(0 <= attended <= total and 1 <= target <= 100 and 0 <= missed <= future, "Invalid totals.", 422)
    deficit = total*target - attended*100
    rate = lambda a, t: round(a*100/t, 2) if t else None
    needed = 0 if deficit <= 0 else None if target == 100 else (deficit+99-target)//(100-target)
    return dict(attended=attended, total=total, rate=rate(attended,total), target=target,
                shortage=max(0, (deficit+99)//100), needed=needed, can_miss=max(0, -deficit//target),
                projected=rate(attended+future-missed, total+future))


def filters(p, cid, since, until):
    sql, args = visible(p)
    if p["role"] == "student":
        sql += " AND r.student=?"
        args.append(p["id"])
    if cid:
        sql += " AND c.id=?"
        args.append(cid)
    sql += " AND l.starts BETWEEN ? AND ?"
    args.extend([since, min(until or now(),now())])
    return sql, args


BASE = """ FROM roll r JOIN lectures l ON l.id=r.lecture JOIN classes c ON c.id=l.class_id
           JOIN people u ON u.id=r.student LEFT JOIN marks m ON m.lecture=l.id AND m.student=r.student WHERE """
COUNTS = """SUM(CASE WHEN m.status IN ('Present','Late') THEN 1 ELSE 0 END) AS attended,
            SUM(CASE WHEN m.status IN ('Present','Absent','Late') THEN 1 ELSE 0 END) AS total,
            SUM(CASE WHEN m.status IN ('Requires review','Pending verification') THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN m.status IS NULL THEN 1 ELSE 0 END) AS unmarked"""


@router.get("/stats")
def stats(request: Request, cid: str = "", since: int = 0, until: int = 0,
          target: int = Query(0,ge=0,le=100), future: int = Query(0,ge=0,le=10000),
          missed: int = Query(0,ge=0,le=10000)):
    with access(request) as (db,p):
        policy = db.one("SELECT target,zone FROM institution")
        target = target or policy["target"]
        clause, args = filters(p,cid,since,until)
        groups = db.rows("SELECT c.id,c.subject,c.name,"+COUNTS+BASE+clause+
                         " GROUP BY c.id,c.subject,c.name ORDER BY c.name",args)
        total, attended, pending, unmarked = [sum(r[k] for r in groups) for k in
                                             ("total","attended","pending","unmarked")]
        for g in groups:
            g.update(metrics(g["attended"],g["total"],target))
        recent = db.rows("SELECT l.id,l.title,l.starts,"+COUNTS+BASE+clause+
                         " GROUP BY l.id,l.title,l.starts HAVING SUM(CASE WHEN m.status IN "
                         "('Present','Late','Absent') THEN 1 ELSE 0 END)>0 ORDER BY l.starts DESC LIMIT 14",args)
        for point in recent:
            point["rate"] = round(point["attended"]*100/point["total"],1)
        low, below_target = [], 0
        if p["role"] != "student":
            low_sql = "SELECT u.id,u.name,c.subject,c.name AS section,"+COUNTS+BASE+clause+"""
                  GROUP BY u.id,u.name,c.id,c.name,c.subject HAVING
                  100*SUM(CASE WHEN m.status IN ('Present','Late') THEN 1 ELSE 0 END)
                  < ?*SUM(CASE WHEN m.status IN ('Present','Late','Absent') THEN 1 ELSE 0 END)"""
            low = db.rows(low_sql+" ORDER BY u.name, c.id LIMIT 200", (*args,target))
            below_target = (len({r["id"] for r in low}) if len(low)<200 else
                            db.one("SELECT COUNT(DISTINCT id) AS n FROM (" + low_sql + ") AS flagged",
                                   (*args,target))["n"])
        return dict(summary=metrics(attended,total,target,future,missed), classes=groups,
                    recent=recent[::-1], low=low, below_target=below_target, pending=pending, unmarked=unmarked)


def safe(s):
    v = str(s)
    return "'"+v if v.lstrip().startswith(("=","+","-","@")) or v.startswith(("\r","\t","\n")) else v


def render(rows, fmt):
    out = io.BytesIO()
    if fmt == "csv":
        text = io.StringIO()
        csv.writer(text).writerows([[safe(x) for x in row] for row in rows])
        return text.getvalue().encode("utf-8-sig"), "text/csv"
    if fmt == "xlsx":
        with xlsxwriter.Workbook(out, {"in_memory": True, "strings_to_formulas": False,
                                      "strings_to_urls": False}) as book:
            sheet = book.add_worksheet("Attendance")
            sheet.freeze_panes(1,0)
            header = book.add_format({"bg_color":"#113E38","font_color":"#FFFFFF","bold":True})
            sheet.set_column(0,6,26)
            for i,row in enumerate(rows):
                sheet.write_row(i,0,row,header if not i else None)
            sheet.autofilter(0,0,len(rows)-1,6)
        return out.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    pdf = canvas.Canvas(out, pagesize=landscape(A4))
    pdf.setTitle("Presenza attendance register")
    for offset in range(1,max(len(rows),2),25):
        pdf.setFillColorRGB(.03,.25,.23)
        pdf.setFont("Helvetica-Bold",16)
        pdf.drawString(30,550,"Presenza   /   Attendance register")
        pdf.setFont("Helvetica",9)
        pdf.drawRightString(810,550,f"Page {offset//25+1}")
        for i,row in enumerate([rows[0]] + rows[offset:offset+25]):
            y = 507-i*18
            pdf.setFillColorRGB(.92,.96,.95) if i%2==0 else pdf.setFillColorRGB(1,1,1)
            pdf.rect(26,y-5,790,18,fill=1,stroke=0)
            pdf.setFillColorRGB(.08,.18,.2)
            font = "Helvetica" if i else "Helvetica-Bold"
            pdf.setFont(font,8)
            for x,w,val in zip((30,140,260,370,490,625,735),(105,115,105,115,130,105,75),row):
                s = str(val)
                while pdf.stringWidth(s,font,8)>w:
                    s = s[:-1]
                pdf.drawString(x,y,s)
        pdf.showPage()
    pdf.save()
    return out.getvalue(), "application/pdf"


@router.get("/export/{fmt}")
def export(request: Request, fmt: Literal["csv","xlsx","pdf"], cid: str = "", since: int = 0, until: int = 0):
    with access(request) as (db,p):
        zone = ZoneInfo(db.one("SELECT zone FROM institution")["zone"])
        clause,args = filters(p,cid,since,until)
        rows = db.rows("SELECT l.starts,c.name,c.subject,l.title,u.name AS student,m.status,m.method"+
                       BASE+clause+" ORDER BY l.starts DESC,u.name LIMIT 20001", args)
        require(len(rows) <= 20000, "More than 20,000 rows. Narrow the date range.", 422)
    output = [["Time ("+str(zone)+")","Class","Subject","Lecture","Student","Status","Method"]]
    for r in rows:
        output.append([datetime.fromtimestamp(r["starts"],zone).strftime("%Y-%m-%d %H:%M"),
                       r["name"],r["subject"],r["title"],r["student"],r["status"] or "Unmarked",r["method"] or ""])
    data,mime = render(output,fmt)
    return Response(data, media_type=mime, headers={"Content-Disposition":f'attachment; filename="presenza.{fmt}"'})
