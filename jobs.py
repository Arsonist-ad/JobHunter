"""Manual job listings in the active local library."""
import json
from job_parser import validate_items
from datetime import datetime, timezone

LIMITS = {"title": 120, "company": 120, "location": 120, "source": 2000,
          "description": 40000, "duties": 4000, "required": 4000,
          "preferred": 4000, "notes": 4000}
KINDS = ("未知", "日常实习", "暑期实习", "校招", "社招", "其他")


def ensure_table(db):
    db.execute("CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT NOT NULL)")


def listings(db):
    return [dict(json.loads(payload), id=i) for i, payload in
            db.execute("SELECT id,payload FROM jobs ORDER BY id DESC")]


def save(db, data):
    # Serialize duplicate checks and version checks across local server processes.
    db.execute("BEGIN IMMEDIATE")
    ensure_table(db)
    jid = data.get("id")
    previous = {}
    if jid is not None:
        if type(jid) is not int or not 0 < jid < 2**63 or type(data.get("version")) is not int:
            raise ValueError
        row = db.execute("SELECT payload FROM jobs WHERE id=?", (jid,)).fetchone()
        if not row or (previous := json.loads(row[0]))["version"] != data["version"]:
            return 409, {"error": "岗位已修改或删除。请保留输入，核对最新内容后再编辑。"}
    if data.get("delete") is True:
        if not previous:
            raise ValueError
        db.execute("DELETE FROM jobs WHERE id=?", (jid,))
        return 200, {"id": jid}
    job = {}
    for key, limit in LIMITS.items():
        value = data.get(key, "")
        if not isinstance(value, str) or len(value) > limit or "\x00" in value:
            raise ValueError
        job[key] = value if key == "description" else value.strip()
    if not job["title"] or data.get("kind", "未知") not in KINDS or type(data.get("favorite", False)) is not bool:
        raise ValueError
    job["extracted"] = validate_items(data.get("extracted", []), job["description"])
    identity = ("company", "title")
    if (job["company"] and data.get("allowDuplicate") is not True
            and any(job[k] != previous.get(k) for k in identity)):
        for other in listings(db):
            if other["id"] != jid and all(other[k].casefold() == job[k].casefold() for k in identity):
                return 409, {"duplicate": True, "error": "已有同公司同名岗位。继续保存会保留两条记录。"}
    now = datetime.now(timezone.utc).isoformat()
    job.update(kind=data.get("kind", "未知"), favorite=data.get("favorite", False),
               created=previous.get("created", now), updated=now, version=previous.get("version", 0)+1)
    payload = json.dumps(job, ensure_ascii=False)
    if jid is None:
        jid = db.execute("INSERT INTO jobs(payload) VALUES (?)", (payload,)).lastrowid
    else:
        db.execute("UPDATE jobs SET payload=? WHERE id=?", (payload, jid))
    return 200, dict(job, id=jid)
