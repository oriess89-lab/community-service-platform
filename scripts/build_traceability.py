"""从两份指导书的实际OOXML生成原文索引及追踪矩阵，不生成业务实现。"""

import argparse
import csv
import hashlib
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
COUNTS = {"C": [6, 7, 8, 8, 8], "T": [7, 7, 7, 6, 7]}
ARTIFACTS = {
    "C1-PURPOSE-1": "docs/development-process.md;app/",
    "C1-1": "docs/requirements.md;docs/user-stories.md",
    "C1-2": "docs/development-process.md",
    "C1-3": "docs/development-process.md;docs/user-stories.md",
    "C1-4": "app/;README.md;docs/development-process.md",
    "C1-5": "docs/git-history.txt;.git/",
    "C1-6": "reports/construction/lab01.md",
    "C1-SUBMIT-1": "docs/development-process.md;README.md",
    "C1-SUBMIT-2": "docs/user-stories.md",
    "C1-SUBMIT-3": "docs/git-history.txt;.git/",
    "C1-SUBMIT-4": "reports/construction/lab01.md",
    "T5-1": "docs/test-plan.md;docs/test-cases.csv",
}


def read_document(path):
    with zipfile.ZipFile(path) as archive:
        body = ET.fromstring(archive.read("word/document.xml")).find(f"{W}body")
        paragraphs = []
        for number, paragraph in enumerate(body.iter(f"{W}p"), 1):
            text = "".join(node.text or "" for node in paragraph.iter(f"{W}t"))
            if text.strip():
                paragraphs.append({"paragraph": number, "text": text})
    return {"filename": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "paragraphs": paragraphs}


def extract(course, document):
    rows, lab, section, last = [], 0, None, None
    requirement_counts = [0] * 5
    groups = {"PRELUDE": [], "REPORT": [], "RUBRIC": [], "NOTES": []}
    global_group = "PRELUDE"
    for paragraph in document["paragraphs"]:
        text = paragraph["text"]
        if re.match(r"实验[一二三四五]：", text):
            lab += 1
            section, last = None, None
            continue
        if text.startswith("二、实验报告"):
            section, global_group = "global", "REPORT"
        elif text.startswith("三、实验评分"):
            section, global_group = "global", "RUBRIC"
        elif text.startswith(("四、注意事项", "注意事项：")):
            section, global_group = "global", "NOTES"
        if lab == 0 or section == "global":
            groups[global_group].append(paragraph)
            continue
        if text.startswith("1. 实验目的"):
            section, last = "purpose", None
            continue
        if text.startswith("2. 实验要求"):
            section, last = "requirement", None
            continue
        if text.startswith("3. 实验提交"):
            section, last = "submission", None
            continue
        if text.startswith("对应教材"):
            continue
        if section == "requirement":
            match = re.match(r"(\d+)\.\s*(.*)", text)
            if match:
                requirement_counts[lab - 1] += 1
                number = int(match.group(1))
                last = {"requirement_id": f"{course}{lab}-{number}", "course": course, "lab": lab,
                        "kind": section, "source_text": text, "source_paragraph": paragraph["paragraph"]}
                rows.append(last)
            elif last:
                last["source_text"] += " | " + text
        elif section in {"purpose", "submission"}:
            number = 1 + sum(row["course"] == course and row["lab"] == lab and row["kind"] == section for row in rows)
            suffix = "PURPOSE" if section == "purpose" else "SUBMIT"
            rows.append({"requirement_id": f"{course}{lab}-{suffix}-{number}", "course": course, "lab": lab,
                         "kind": section, "source_text": text, "source_paragraph": paragraph["paragraph"]})
    if requirement_counts != COUNTS[course]:
        raise ValueError(f"Unexpected requirements: {course} {requirement_counts}, expected {COUNTS[course]}")
    for group, paragraphs in groups.items():
        rows.append({"requirement_id": f"{course}-GLOBAL-{group}", "course": course, "lab": "global",
                     "kind": group.lower(), "source_text": " | ".join(item["text"] for item in paragraphs),
                     "source_paragraph": paragraphs[0]["paragraph"] if paragraphs else ""})
    for row in rows:
        rid = row["requirement_id"]
        current = rid in ARTIFACTS
        row.update(source=document["filename"], artifact=ARTIFACTS.get(rid, "待对应增量建立"),
                   planned_verification="阶段一文档审查/基础验证" if current else "见docs/test-plan.md及后续用例",
                   status=("报告素材已完成，最终Word待汇编" if rid == "C1-6" else "第一阶段已落实，见验收记录") if current else "后续阶段待实施/持续跟踪",
                   evidence="docs/stage01-acceptance.md;evidence/construction/lab01" if current else "",
                   report_section=f"{'构造' if course == 'C' else '测试'}实验{row['lab']}")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--construction", type=Path, required=True)
    parser.add_argument("--testing", type=Path, required=True)
    args = parser.parse_args()
    documents = {"C": read_document(args.construction), "T": read_document(args.testing)}
    (ROOT / "docs/source-inventory.json").write_text(json.dumps(documents, ensure_ascii=False, indent=2), encoding="utf-8")
    rows = [row for course, document in documents.items() for row in extract(course, document)]
    for filename in ("requirements.md", "user-stories.md"):
        for line in (ROOT / "docs" / filename).read_text(encoding="utf-8").splitlines():
            if not line.lstrip().startswith("|"):
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if not cells or not re.fullmatch(r"(?:FR-[A-Z]+-\d+|BR-\d+|NFR-[A-Z]+-\d+|US-\d+)", cells[0]):
                continue
            rows.append({"requirement_id": cells[0], "course": "joint", "lab": "cross-stage", "kind": "confirmed-baseline",
                         "source_text": " | ".join(cells[1:]), "source_paragraph": "", "source": f"docs/{filename}（用户已确认基线）",
                         "artifact": f"docs/{filename}", "planned_verification": "见验收条件及docs/test-plan.md",
                         "status": "基线已确认；业务实现及专项测试待后续阶段", "evidence": "", "report_section": "两课共享需求"})
    override_path = ROOT / "docs/traceability-status.json"
    overrides = json.loads(override_path.read_text(encoding="utf-8")) if override_path.exists() else {}
    for row in rows:
        row.update(overrides.get(row["requirement_id"], {}))
    with (ROOT / "docs/traceability.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({"matrix_rows": len(rows), "construction_numbered_requirements": sum(COUNTS['C']), "testing_numbered_requirements": sum(COUNTS['T'])}))


if __name__ == "__main__":
    main()
