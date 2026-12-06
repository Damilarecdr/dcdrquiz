"""Simple DOCX importer.

Expected layout:
1. Question text
A. First option
B. Second option
C. Third option
D. Fourth option
Correct Answer: B

The importer previews parsed questions. It does not save until the coordinator confirms.
"""
import re
from docx import Document

QUESTION_RE = re.compile(r"^\s*(\d+)[.)]\s*(.+)$")
OPTION_RE = re.compile(r"^\s*([A-H])[.)]\s*(.+)$", re.I)
ANSWER_RE = re.compile(r"^\s*(?:correct\s*answer|answer)\s*:\s*([A-H])\s*$", re.I)

def parse_docx(uploaded_file):
    doc = Document(uploaded_file)
    lines = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    questions, current = [], None
    for line in lines:
        qm = QUESTION_RE.match(line)
        om = OPTION_RE.match(line)
        am = ANSWER_RE.match(line)
        if qm:
            if current:
                questions.append(current)
            current = {"text": qm.group(2), "options": [], "answer": ""}
        elif current and om:
            current["options"].append({"label": om.group(1).upper(), "text": om.group(2)})
        elif current and am:
            current["answer"] = am.group(1).upper()
        elif current:
            current["text"] += "\n" + line
    if current:
        questions.append(current)
    for q in questions:
        labels = {o["label"] for o in q["options"]}
        if len(q["options"]) < 2 or q["answer"] not in labels:
            q["warning"] = "Check options and correct answer before saving."
        else:
            q["warning"] = ""
    return questions
