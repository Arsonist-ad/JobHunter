"""Manual, local application records referencing immutable resume versions."""
from datetime import date
import json

import jobs
import matching
import practice
import resumes
import resume_pdf

STAGES = ("已投递", "笔试", "面试", "录用", "被拒", "主动结束")


def ensure_table(db):
    practice.ensure_table(db)
    db.execute("CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT NOT NULL)")


def day(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError
    return value


def snapshot(db):
    jobs.ensure_table(db)
    resumes.ensure_table(db)
    versions = {}
    for job, number, created in db.execute(
            "SELECT job,number,created FROM resumes WHERE number>0 ORDER BY number DESC"):
        versions.setdefault(job, []).append(dict(number=number, created=created))
    options = [dict(id=j["id"], title=j["title"], company=j["company"], version=j["version"])
               for j in jobs.listings(db)]
    counts = dict(db.execute("SELECT application,count(*) FROM practice_sessions GROUP BY application"))
    rows = [dict(json.loads(payload), id=i, practiceCount=counts.get(i, 0)) for i, payload in
            db.execute("SELECT id,payload FROM applications ORDER BY id DESC")]
    recent = db.execute("SELECT job FROM resumes JOIN jobs ON jobs.id=resumes.job "
                        "WHERE number=0 ORDER BY resumes.created DESC,resumes.rowid DESC LIMIT 1").fetchone()
    return dict(rows=rows, jobs=options, versions=versions, stages=STAGES,
                recent=recent[0] if recent else None)


def handle(db, data):
    action = data["action"]
    if action not in ("load", "save", "delete", "preview", "practice", "savePractice", "readPractice", "deletePractice"):
        raise ValueError
    db.execute("BEGIN IMMEDIATE" if action in ("save", "delete", "savePractice", "deletePractice") else "BEGIN")
    ensure_table(db)
    if action == "load":
        return 200, snapshot(db)
    old = None
    if "id" in data:
        uid = resumes.integer(data["id"])
        row = db.execute("SELECT payload FROM applications WHERE id=?", (uid,)).fetchone()
        if not row or json.loads(row[0])["revision"] != resumes.integer(data["revision"]):
            return 409, {"error": "记录已被修改或删除。请保留输入并刷新投递列表。"}
        old = json.loads(row[0])
    if old and action in ("savePractice", "readPractice", "deletePractice"):
        return practice.history(db, uid, old, data)
    if action == "practice" and old:
        current = db.execute("SELECT payload FROM jobs WHERE id=?", (old["job"],)).fetchone()
        requirements = [r["text"] for r in matching.requirements(dict(json.loads(current[0]),id=old["job"]))] if current else []
        parts = resumes.version(db, old)["parts"] if old["number"] else []
        return 200, dict(history=practice.list_saved(db, uid), requirements=requirements, parts=[p["text"] for p in parts])
    if action == "preview" and old:
        document = resume_pdf.render(resumes.version(db, old))
        # Reflow the saved content inside a narrow, script-free reading pane.
        return 200, {"html": document.replace("</style>", "@media screen{body{width:auto;padding:12px}.row{flex-wrap:wrap}}</style>", 1)}
    if action == "delete" and old:
        db.execute("DELETE FROM practice_sessions WHERE application=?", (uid,))
        db.execute("DELETE FROM applications WHERE id=?", (uid,))
        return 200, snapshot(db)
    if action != "save":
        raise ValueError
    job = resumes.integer(data["job"])
    if old and old["job"] == job:
        title, company = old["title"], old["company"]
    else:
        source = db.execute("SELECT payload FROM jobs WHERE id=?", (job,)).fetchone()
        if not source or json.loads(source[0])["version"] != resumes.integer(data["jobVersion"]):
            return 409, {"error": "岗位已修改或删除，请刷新后重新核对。"}
        listing = json.loads(source[0])
        title, company = listing["title"], listing["company"]
    number = data["number"]
    if number is not None:
        resumes.version(db, {"job": job, "number": number})
    stage = data["stage"]
    if stage not in STAGES or not isinstance(data["next"], str) or len(data["next"]) > 500:
        raise ValueError
    submitted = day(data["submitted"])
    due = day(data["due"]) if data["due"] != "" else ""
    if due and due < submitted:
        return 400, {"error": "跟进日期不能早于投递日期。"}
    item = dict(job=job, title=title, company=company, number=number, stage=stage,
                submitted=submitted, due=due, next=data["next"].strip(),
                revision=old["revision"]+1 if old else 1)
    payload = json.dumps(item, ensure_ascii=False)
    if old:
        db.execute("UPDATE applications SET payload=? WHERE id=?", (payload, uid))
    else:
        db.execute("INSERT INTO applications(payload) VALUES (?)", (payload,))
    return 200, snapshot(db)
