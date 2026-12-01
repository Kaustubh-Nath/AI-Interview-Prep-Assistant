"""Create portable analytics exports locally without transmitting candidate data."""

from html import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import CondPageBreak, LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

from analytics.insights import findings, roadmap
from analytics.metrics import LIMITATIONS, METRIC_DEFINITIONS, breakdown, dimension_breakdown, performance, readiness
from models.analytics import AnalyticsSession
from models.intelligence import CandidateContext, JobContext


def analytics_export(session: AnalyticsSession, profile: CandidateContext | None = None,
                     job: JobContext | None = None, *, include_answers: bool = False) -> dict:
    metrics = performance(session)
    insights = findings(session, profile, job)
    rows = []
    for row in session.questions:
        evaluation = row.evaluation
        item = {
            "number": row.number, "category": row.question.category, "topic": row.question.topic,
            "difficulty": row.question.difficulty, "status": row.status,
            "score": evaluation.score if evaluation else None,
            "assessment": evaluation.assessment.model_dump(mode="json", exclude={"evaluation_id", "question_id"})
            if evaluation and evaluation.assessment else None,
        }
        if include_answers:
            item.update(question=row.question.question, answer=row.answer,
                        feedback=evaluation.model_dump(mode="json", exclude={"assessment"}) if evaluation else None)
        rows.append(item)
    versions = sorted({item["assessment"]["rubric_version"] if item["assessment"] else "legacy"
                       for item in rows if item["score"] is not None})
    return {
        "schema_version": "1.0",
        "session": session.model_dump(mode="json", exclude={"questions", "id", "context_fingerprint"}),
        "rubric_versions": versions,
        "metric_definitions": METRIC_DEFINITIONS, "metrics": metrics, "preparation_indicator": readiness(metrics),
        "breakdowns": {field: breakdown(session.questions, field)
                       for field in ("topic", "skill", "category", "difficulty")},
        "dimensions": dimension_breakdown(session.questions),
        "findings": insights, "learning_roadmap": roadmap(session, insights),
        "questions": rows, "limitations": LIMITATIONS, "includes_answers": include_answers,
    }


def score_string(score: float | None, suffix: str = "/10") -> str:
    return f"{score:.2f}{suffix}" if score is not None else "Unavailable"


def performance_pdf(report: dict) -> bytes:
    """Render tables and a flowing, opt-in appendix into an in-memory PDF."""
    output = BytesIO()
    document = SimpleDocTemplate(
        output, pagesize=A4, rightMargin=42, leftMargin=42, topMargin=44, bottomMargin=42,
        title="Interview Performance Report",
    )
    styles = getSampleStyleSheet()
    ink = colors.HexColor("#15334A")
    styles["Title"].textColor = ink
    styles["Title"].alignment = 0
    styles["Heading2"].textColor = ink
    styles["BodyText"].leading = 14
    table_body = ParagraphStyle("TableBody", parent=styles["BodyText"], fontSize=9, leading=12)
    table_header = ParagraphStyle("TableHeader", parent=table_body, fontName="Helvetica-Bold", textColor=colors.white)
    story = []

    def paragraph(value: object, style="BodyText") -> None:
        story.append(Paragraph(escape(str(value)).replace("\n", "<br/>"), styles[style]))

    def table(headers, rows, fractions) -> None:
        if not rows:
            paragraph("No data available.")
            return
        grid = [[Paragraph(escape(str(item)), table_header if index == 0 else table_body) for item in row]
                for index, row in enumerate([headers, *rows])]
        sheet = LongTable(grid, colWidths=[document.width * value for value in fractions],
                          repeatRows=1, splitInRow=1, hAlign="LEFT")
        sheet.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), ink),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EAF2F6")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.extend((sheet, Spacer(1, 9)))

    session, metrics = report["session"], report["metrics"]
    paragraph("Interview Performance Report", "Title")
    paragraph(f'{session["session_type"]} | {session["role"]} | {session["recorded_at"]}')
    paragraph("Executive performance summary", "Heading2")
    score = metrics["overall_score"]
    overall = f"{score:.2f}/10 ({score * 10:.1f}%)" if score is not None else "Unavailable"
    table(["Overall score", "Assessment coverage", "Evaluated / presented"], [[
        overall, score_string(metrics["assessment_coverage"], "%"),
        f'{metrics["evaluations"]} / {metrics["questions_presented"]}',
    ]], [0.35, 0.34, 0.31])
    paragraph(report["preparation_indicator"])
    paragraph("Interview configuration", "Heading2")
    config = session["configuration"]
    for key in ("category", "experience_level", "difficulty", "mode", "target_company", "preferred_topic",
                "preferred_topics", "question_count", "duration_minutes"):
        if config.get(key) is not None:
            value = config[key]
            paragraph(f"{key.replace('_', ' ').title()}: " + (", ".join(value) if isinstance(value, list) else str(value)))
    paragraph(f'Completion: {session["completion_reason"]}')
    if metrics["active_seconds"] is not None:
        paragraph(f'Active time: {metrics["active_seconds"]:.0f} seconds')
    paragraph("Evaluation methodology", "Heading2")
    paragraph("Question scores use the weighted mean of valid rubric dimensions. The session score averages evaluated questions. Legacy records retain their original score.")
    paragraph(METRIC_DEFINITIONS["assessment_coverage"])
    paragraph("Rubric versions: " + (", ".join(report["rubric_versions"]) or "None"))
    for field in ("topic", "category", "difficulty"):
        story.append(CondPageBreak(72))
        paragraph(f"{field.title()} performance", "Heading2")
        table([field.title(), "Mean score", "Evaluations"],
              [[item["label"], score_string(item["mean"]), item["evaluations"]]
               for item in report["breakdowns"][field]], [.58, .22, .20])
    story.append(CondPageBreak(72))
    paragraph("Question scores", "Heading2")
    table(["#", "Topic", "Status", "Score"], [[item["number"], item["topic"], item["status"], score_string(item["score"])]
          for item in report["questions"]], [.08, .44, .25, .23])
    for heading, kinds in (
        ("Strengths", {"Strength", "Demonstrated concept"}),
        ("Improvement areas", {"Improvement area", "Factual correction"}),
        ("Knowledge gaps", {"Knowledge gap", "Confirmed gap", "Unassessed"}),
    ):
        paragraph(heading, "Heading2")
        entries = [item for item in report["findings"] if item["kind"] in kinds]
        for item in entries:
            suffix = " (preliminary)" if item["preliminary"] else ""
            paragraph(f'{item["topic"]}: {item["observation"]} [{item["evaluations"]} evaluations]{suffix}')
        if not entries:
            paragraph("No findings available.")
    paragraph("Personalized learning roadmap", "Heading2")
    for item in report["learning_roadmap"]:
        paragraph(f'{item["priority"]} | {item["topic"]} - {item["reason"]}', "Heading3")
        for key in ("evidence", "objective", "activity", "criterion"):
            paragraph(f"{key.title()}: {item[key]}")
    paragraph("Scoring limitations", "Heading2")
    for item in report["limitations"]:
        paragraph(item)
    if report["includes_answers"]:
        paragraph("Detailed appendix - submitted answers and feedback", "Heading2")
        for row in report["questions"]:
            paragraph(f'Question {row["number"]} | {row["status"]}', "Heading3")
            paragraph(row["question"])
            paragraph("Submitted answer: " + (row["answer"] or "Not submitted"))
            for key, value in (row["feedback"] or {}).items():
                if value is not None and value != []:
                    paragraph(f"{key.replace('_', ' ').title()}: " +
                              ("; ".join(value) if isinstance(value, list) else str(value)))
            if row["assessment"]:
                for name, dimension in row["assessment"]["dimensions"].items():
                    paragraph(f"{name.replace('_', ' ').title()} ({dimension['score']:.2f}/10): {dimension['explanation']}")

    def footer(canvas, doc) -> None:
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#C7D7E2"))
        canvas.line(42, 31, A4[0] - 42, 31)
        canvas.setFillColor(ink)
        canvas.setFont("Helvetica", 9)
        canvas.drawString(42, 18, "Interview preparation")
        canvas.drawRightString(A4[0] - 42, 18, f"Page {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()
