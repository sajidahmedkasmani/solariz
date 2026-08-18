"""PDF rendering for module 11 using ReportLab."""
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable,
)

from .contract_service import COMPANY

INK = colors.HexColor("#12203A")
AMBER = colors.HexColor("#E08A00")
MUTED = colors.HexColor("#5A6B87")
RULE = colors.HexColor("#C9D3E2")


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=base["Title"], fontName="Helvetica-Bold",
                                fontSize=18, textColor=INK, spaceAfter=2, alignment=0),
        "eyebrow": ParagraphStyle("e", parent=base["Normal"], fontName="Helvetica-Bold",
                                  fontSize=7.5, textColor=AMBER, spaceAfter=6),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="Helvetica-Bold",
                             fontSize=10.5, textColor=INK, spaceBefore=12, spaceAfter=5),
        "body": ParagraphStyle("b", parent=base["Normal"], fontName="Helvetica",
                               fontSize=9, leading=13.5, textColor=colors.HexColor("#26354F"),
                               alignment=TA_JUSTIFY, spaceAfter=6),
        "small": ParagraphStyle("s", parent=base["Normal"], fontName="Helvetica",
                                fontSize=7.5, leading=10, textColor=MUTED),
        "mono": ParagraphStyle("m", parent=base["Normal"], fontName="Courier",
                               fontSize=7.5, leading=10, textColor=INK),
    }


def _table(data, widths, header=True):
    t = Table(data, colWidths=widths, hAlign="LEFT")
    style = [
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#26354F")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, RULE),
    ]
    if header:
        style += [
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("TEXTCOLOR", (0, 0), (-1, 0), INK),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2F8")),
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK),
        ]
    t.setStyle(TableStyle(style))
    return t


def render_pdf(contract) -> BytesIO:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=18 * mm,
        title=f"{contract.contract_no} — Installation Agreement",
    )
    s = _styles()
    story = []

    story.append(Paragraph("SOLAR INSTALLATION AGREEMENT", s["eyebrow"]))
    story.append(Paragraph(contract.contract_no, s["title"]))
    story.append(Paragraph(
        f"{COMPANY['name']} &nbsp;•&nbsp; {COMPANY['ntn']} &nbsp;•&nbsp; {COMPANY['address']}",
        s["small"]))
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=1.2, color=INK, spaceAfter=10))

    cust = contract.customer
    meta = [
        ["Customer", cust.full_name if cust else "—",
         "Status", contract.status.replace("_", " ").title()],
        ["Address", (cust.address or "—") if cust else "—",
         "Quotation", contract.quotation.quotation_no if contract.quotation else "—"],
        ["Contact", (cust.phone or "—") if cust else "—",
         "Version", str(contract.version)],
        ["System", f"{contract.system_capacity_kw:g} kW {contract.system_type.replace('_', '-')}",
         "Valid until", str(contract.expiry_date or "—")],
        ["Contract value", f"PKR {contract.contract_value:,.0f}",
         "Timeline", f"{contract.installation_days} working days"],
    ]
    story.append(_table(meta, [24 * mm, 62 * mm, 22 * mm, 66 * mm], header=False))

    story.append(Paragraph("1. Scope of work", s["h2"]))
    for line in contract.scope:
        story.append(Paragraph(f"•&nbsp;&nbsp;{line}", s["body"]))

    if contract.equipment:
        story.append(Paragraph("2. Equipment supplied", s["h2"]))
        rows = [["Item", "Specification", "Qty"]]
        for item in contract.equipment:
            rows.append([item.get("item", "—"), item.get("spec", "—"),
                         str(item.get("qty", "—"))])
        story.append(_table(rows, [50 * mm, 100 * mm, 24 * mm]))

    story.append(Paragraph("3. Payment schedule", s["h2"]))
    rows = [["#", "Milestone", "Trigger", "Share", "Amount (PKR)"]]
    for m in contract.schedule:
        rows.append([str(m["milestone"]), m["label"], m["trigger"],
                     f"{m['percentage']}%", f"{m['amount']:,}"])
    story.append(_table(rows, [8 * mm, 44 * mm, 60 * mm, 16 * mm, 46 * mm]))

    story.append(Paragraph("4. Warranty", s["h2"]))
    rows = [["Component", "Term", "Covered by"]]
    for w in contract.warranty:
        rows.append([w["component"], w["term"], w["covered_by"]])
    story.append(_table(rows, [58 * mm, 76 * mm, 40 * mm]))

    story.append(Paragraph("5. Terms and conditions", s["h2"]))
    for clause in contract.clauses:
        story.append(Paragraph(f"<b>{clause['no']}. {clause['title']}</b>", s["body"]))
        story.append(Paragraph(clause["body"], s["body"]))

    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1, color=INK, spaceAfter=8))

    if contract.status == "SIGNED":
        story.append(Paragraph("Electronic acceptance record", s["h2"]))
        sig = [
            ["Signed by", contract.signatory_name or "—"],
            ["CNIC", contract.signatory_cnic or "—"],
            ["Timestamp (UTC)", contract.signed_at.strftime("%d %b %Y, %H:%M:%S")],
            ["IP address", contract.signatory_ip or "—"],
            ["Verification code", contract.verification_code or "—"],
        ]
        story.append(_table(sig, [38 * mm, 136 * mm], header=False))
        story.append(Spacer(1, 4))
        story.append(Paragraph("Document hash (SHA-256)", s["small"]))
        story.append(Paragraph(contract.document_hash or "—", s["mono"]))
        story.append(Spacer(1, 4))
        story.append(Paragraph(
            "This agreement was accepted electronically under the Electronic Transactions "
            "Ordinance 2002. Verify it at solarease.pk/verify using the code above.",
            s["small"]))
    else:
        story.append(Paragraph(
            f"UNSIGNED — this copy is for review only. Current status: {contract.status}.",
            s["small"]))

    doc.build(story)
    buf.seek(0)
    return buf
