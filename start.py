"""Serve the built UI and a local, single-user experience library."""
import json
import http.client
from model import check_model, diagnosis, generate, validate, EFFORTS
import shutil
import tempfile
import secrets
import socket
import os
import sqlite3
from datetime import datetime
import re
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from contextlib import closing
import jobs
import matching
import resumes
import resume_pdf
import applications
import practice
from storage import Locations, StorageError, storage_message, open_db

DIST = Path(__file__).resolve().parent / "dist"
DATA = Path(os.getenv("A_DATA_DIR") or Path.home() / ".a-career")
DB = DATA / "records.db"
locations = None
HOST = "127.0.0.1"
PORT = int(os.getenv("A_PORT", "8767"))
ORIGIN = f"http://{HOST}:{PORT}"


def init_db():
    global locations, DB
    if locations is None or locations.db != DB.absolute():
        locations = Locations(DB)
    DB = locations.db
    if locations.broken or (locations.file.exists() and not locations.available()):
        return
    existing = DB.exists()
    DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(open_db(DB) if existing else sqlite3.connect(DB)) as db, db:
        jobs.ensure_table(db)
        matching.ensure_table(db)
        resumes.ensure_table(db)
        applications.ensure_table(db)
        db.execute("CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT NOT NULL)")
        db.execute("""CREATE TABLE IF NOT EXISTS record_history(
            record_id INTEGER NOT NULL, version INTEGER NOT NULL, replaced_at TEXT NOT NULL,
            payload TEXT NOT NULL, PRIMARY KEY(record_id,version))""")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='profile'").fetchone():
            db.execute("CREATE TABLE profile(id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)")
            if existing:
                db.execute("INSERT INTO profile VALUES(1,'{}')")


def read_profile():
    with closing(open_db(DB)) as db:
        row = db.execute("SELECT payload FROM profile WHERE id=1").fetchone()
        return json.loads(row[0]) if row else None


def save_profile(data):
    fields = {}
    for key in ("major","degree","graduation","goal"):
        value = data.get(key,"").strip()
        if len(value)>100:
            raise ValueError
        if value:
            fields[key]=value
    if "graduation" in fields and not re.fullmatch(r"[1-9][0-9]{3}-(0[1-9]|1[0-2])",fields["graduation"]):
        raise ValueError
    if fields and data.get("share") is True:
        fields["share"]=True
    with closing(open_db(DB)) as db, db:
        db.execute("INSERT OR REPLACE INTO profile VALUES(1,?)",(json.dumps(fields),))
    return fields


def read_config():
    path = locations.config
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf8"))


def public_config(cfg):
    return {**{k:v for k,v in cfg.items() if k in ("provider","base","model","revision","effort")},
            "enabled":bool(cfg),"hasKey":bool(cfg.get("key")),"codexAvailable":bool(shutil.which("codex"))}


def save_config(data):
    path = locations.config
    if not data.get("enabled"):
        path.unlink(missing_ok=True)
        return public_config({})
    cfg = {"provider":data["provider"],"revision":secrets.token_hex(16)}
    cfg["effort"]=data.get("effort","")
    if cfg["effort"] not in EFFORTS:
        raise ValueError
    if cfg["provider"] == "api":
        cfg.update({k:data[k].strip() for k in ("base","model","key")})
        if not cfg["key"] and data.get("revision"):
            old = read_config()
            if old.get("revision")==data["revision"] and old.get("base")==cfg["base"]:
                cfg["key"] = old["key"]
        validate(cfg)
    elif cfg["provider"] != "codex" or not shutil.which("codex"):
        raise ValueError
    else:
        cfg["model"]=data.get("model","").strip()
        if cfg["model"] not in ("","gpt-6-luna","gpt-6.2-sol","gpt-6.3-astra"):
            raise ValueError
    with tempfile.NamedTemporaryFile("w",dir=path.parent,encoding="utf8",delete=False) as f:
        temp=Path(f.name)
        try:
            json.dump(cfg,f)
            f.close()
            os.replace(temp,path)
        finally:
            temp.unlink(missing_ok=True)
    return public_config(cfg)


class Handler(BaseHTTPRequestHandler):
    def send_data(self, data, mime="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        try:
            with locations.lock:
                return self.get_resource()
        except (sqlite3.Error,OSError):
            return self.send_error(503)

    def get_resource(self):
        if self.headers.get("Host") != f"{HOST}:{PORT}":
            return self.send_error(403)
        if (self.path.startswith("/records") or self.path in ("/profile","/jobs","/matching")) and not locations.available():
            return self.send_error(503)
        if self.path == "/profile":
            return self.send_data(json.dumps(read_profile()).encode())
        if self.path == "/storage":
            return self.send_data(json.dumps(locations.describe()).encode())
        if self.path == "/config":
            try:
                cfg=read_config()
            except (OSError,ValueError):
                return self.send_error(500)
            return self.send_data(json.dumps(public_config(cfg)).encode())
        if re.fullmatch(r"/records/[0-9]{1,18}/history", self.path):
            with closing(open_db(DB)) as db:
                rows=db.execute("SELECT version,replaced_at,payload FROM record_history WHERE record_id=? ORDER BY version DESC",
                                (int(self.path.split('/')[2]),))
                return self.send_data(json.dumps([dict(json.loads(p),version=v,replacedAt=t) for v,t,p in rows]).encode())
        if self.path == "/matching":
            with closing(open_db(DB)) as db, db:
                jobs.ensure_table(db)
                result = matching.snapshot(db)
                result["jobs"] = [dict(id=j["id"],title=j["title"],company=j["company"],kind=j["kind"],
                                       version=j["version"],requirements=matching.requirements(j))
                                  for j in jobs.listings(db)]
            return self.send_data(json.dumps(result).encode())
        if self.path == "/jobs":
            with closing(open_db(DB)) as db, db:
                jobs.ensure_table(db)  # A recovered library may predate jobs.
                rows = jobs.listings(db)
            return self.send_data(json.dumps(rows).encode())
        if self.path == "/records":
            with closing(open_db(DB)) as db:
                rows = db.execute("SELECT id, payload FROM records ORDER BY id DESC")
                return self.send_data(json.dumps([dict(json.loads(p), id=i) for i,p in rows]).encode())
        name = self.path.split("?")[0].lstrip("/") or "index.html"
        path = (DIST / name).resolve()
        mime = {".js":"application/javascript",".css":"text/css",".html":"text/html; charset=utf-8",".svg":"image/svg+xml"}
        if not path.is_relative_to(DIST) or not path.is_file() or path.suffix not in mime:
            return self.send_error(404)
        self.send_data(path.read_bytes(), mime[path.suffix])

    def do_POST(self):
        global DB
        if self.path == "/model/check":
            if (self.headers.get("Host") != f"{HOST}:{PORT}" or self.headers.get("Origin") != ORIGIN
                    or self.headers.get("Content-Type") != "application/json"):
                return self.send_error(403)
            try:
                length = int(self.headers.get("Content-Length","0"))
                if not 0 < length < 500000:
                    raise ValueError
                form = json.loads(self.rfile.read(length))
                if not isinstance(form,dict):
                    raise ValueError
            except ValueError:
                return self.send_error(400)
            return self.send_data(json.dumps(check_model(form,read_config)).encode())
        if (self.headers.get("Host") != f"{HOST}:{PORT}" or self.headers.get("Origin") != ORIGIN
                or self.path not in ("/practice/suggest","/applications","/resumes","/resumes/rewrite","/matching","/matching/suggest","/jobs","/jobs/parse","/records","/ai","/config","/profile","/storage/select","/storage/apply","/storage/export") or self.headers.get("Content-Type") != "application/json"):
            return self.send_error(403)
        try:
            length = int(self.headers.get("Content-Length","0"))
            if not 0 < length < 500000:
                raise ValueError
            data = json.loads(self.rfile.read(length))
            if not isinstance(data,dict):
                raise ValueError
            if self.path == "/resumes":
                return self.resume_request(data)
            if self.path in ("/practice/suggest","/ai","/jobs/parse","/matching/suggest","/resumes/rewrite"):
                rewrite = None
                exercise = None
                evidence = None
                job_text = None
                if self.headers.get("X-Library") != locations.version:
                    return self.send_data(json.dumps({"error":"资料库已切换，请刷新。"}).encode())
                streaming = False
                try:
                    if self.path == "/practice/suggest":
                        exercise = practice.context(data)
                        data = {"revision":data["revision"]}
                    if self.path == "/resumes/rewrite":
                        with locations.lock:
                            if self.headers.get("X-Library") != locations.version or not locations.available():
                                return self.send_error(409)
                            with closing(open_db(DB)) as db, db:
                                rewrite = resumes.rewrite_context(db,data)
                        data = {"revision":data["revision"]}
                    if self.path == "/matching/suggest":
                        if not data.get("revision"):
                            return self.send_error(400)
                        with locations.lock:
                            if self.headers.get("X-Library") != locations.version or not locations.available():
                                return self.send_error(409)
                            with closing(open_db(DB)) as db, db:
                                evidence = matching.evidence_context(db,data)
                        data = {"revision":data["revision"]}
                    if self.path == "/jobs/parse":
                        if set(data) != {"revision","description","confirmed"} or data["confirmed"] is not True:
                            return self.send_error(400)
                        job_text = data["description"]
                        if not data["revision"] or not isinstance(job_text,str) or not job_text.strip() or len(job_text)>40000:
                            return self.send_error(400)
                    share = data.pop("shareProfile",False)
                    data.pop("profile",None)
                    if data.get("revision"):
                        cfg=read_config()
                        if cfg.get("revision") != data["revision"]:
                            return self.send_data(json.dumps({"error":"配置已变更，请刷新页面。"}).encode())
                        data={**{k:data[k] for k in ("kind","turns","finish","facts","previous","survey") if k in data},**cfg}
                    elif data.get("provider")=="codex":
                        return self.send_error(403)
                    if share is True:
                        profile = read_profile() or {}
                        if profile.pop("share",False):
                            data["profile"]=profile
                    self.send_response(200)
                    self.send_header("Content-Type","application/x-ndjson")
                    self.send_header("Cache-Control","no-store")
                    self.end_headers()
                    streaming = True
                    def event(obj):
                        self.wfile.write((json.dumps(obj)+"\n").encode())
                        self.wfile.flush()
                    result = generate(data,lambda stage:event({"stage":stage}),job_text=job_text,evidence=evidence,rewrite=rewrite,exercise=exercise)
                except (ValueError, IndexError, KeyError, TypeError, AttributeError, OverflowError, StopIteration):
                    result = {"error":("无法核对引用，请继续使用本地题目。" if self.path == "/practice/suggest" else
                                       "原文已变化或建议未通过校验，请核对来源或手动编辑。" if self.path == "/resumes/rewrite" else
                                       "无法核对证据。请刷新资料或手动选择经历。" if self.path == "/matching/suggest" else
                                       "未能核对招聘原句或分类，请手动填写或重试。" if job_text is not None else
                                       "模型未返回有效问卷，请核对服务配置或切换模型。" if data.get("survey") is True
                                       else "请检查服务地址和配置，或重试。模型需返回完整的 JSON 草稿。")}
                except (OSError,http.client.HTTPException) as exc:
                    result = {"error":diagnosis(exc,"response")[1]+" 请求可能已计费，未自动重发。"}
                if not streaming:
                    return self.send_data(json.dumps(result).encode())
                try:
                    return event({"result":result})
                except ConnectionError:
                    return
            if self.path == "/storage/select":
                if self.headers.get("X-Library") != locations.version:
                    return self.send_error(409)
                result=locations.preview(data["kind"],data.get("reset") is True)
                return self.send_data(json.dumps(result).encode())
            with locations.lock:
                if self.headers.get("X-Library") != locations.version:
                    return self.send_data(json.dumps({"error":"资料库已切换，请刷新页面。"}).encode(),status=409)
                if self.path == "/storage/apply" and data.get("confirmed") is True:
                    result=locations.apply(data["token"])
                    DB=locations.db
                    return self.send_data(json.dumps(result).encode())
                if not locations.available():
                    raise StorageError("资料库不可用，请重新连接磁盘并刷新页面。")
                if self.path == "/applications":
                    with closing(open_db(DB)) as db, db:
                        status, result = applications.handle(db, data)
                    return self.send_data(json.dumps(result).encode(), status=status)
                if self.path == "/matching":
                    with closing(open_db(DB)) as db, db:
                        status, result = matching.save(db, data)
                    return self.send_data(json.dumps(result).encode(),status=status)
                if self.path == "/jobs":
                    with closing(open_db(DB)) as db, db:
                        status, result = jobs.save(db, data)
                    return self.send_data(json.dumps(result).encode(), status=status)
                if self.path == "/storage/export":
                    return self.send_data(json.dumps(locations.export_records()).encode())
                if self.path not in ("/records","/profile","/config"):
                    raise ValueError
                return self.write_local(data)
        except (StorageError,OSError,sqlite3.Error) as exc:
            return self.send_data(json.dumps({"error":storage_message(exc)}).encode(),status=503)
        except (ValueError, AttributeError, KeyError, TypeError):
            return self.send_error(400)

    def resume_request(self,data):
        action=data["action"]
        with locations.lock:
            if self.headers.get("X-Library") != locations.version:
                return self.send_data(json.dumps({"error":"资料库已切换，请刷新页面。"}).encode(),status=409)
            if not locations.available():
                raise StorageError("资料库不可用，请重新连接磁盘。")
            with closing(open_db(DB)) as db, db:
                resumes.ensure_table(db)
                status=200
                if action=="load":
                    result=resumes.load(db,data.get("job"))
                    result["folder"]=str(locations.export or "")
                elif action=="preview":
                    result={"html":resume_pdf.render(resumes.clean(data["draft"]))}
                elif action=="history":
                    result=resumes.version(db,data)
                elif action=="impact":
                    result=resumes.impact(db,data["record"])
                elif action in ("draft","version"):
                    status,result=resumes.save(db,data)
                elif action=="export":
                    document=resume_pdf.render(resumes.version(db,data))
                    folder=locations.export
                    if data.get("toFolder") is True and data.get("folder") != str(folder or ""):
                        return self.send_data(json.dumps({"error":"导出目录已改变，请重新打开工作台核对。"}).encode(),status=409)
                else:
                    raise ValueError
        if action!="export":
            return self.send_data(json.dumps(result).encode(),status=status)
        # Chromium can take seconds. Do not hold the library lock during rendering.
        content=resume_pdf.make(document)
        with locations.lock:
            if self.headers.get("X-Library")!=locations.version or folder!=locations.export:
                raise StorageError("导出位置已变化，请核对后重试。")
            if data.get("toFolder") is True:
                stem=f"简历-{data['job']}-V{data['number']}"
                name=resume_pdf.write(folder,stem,content)
                return self.send_data(json.dumps({"name":name}).encode())
        return self.send_data(content,"application/pdf")

    def write_local(self,data):
        if self.path == "/profile":
            try:
                return self.send_data(json.dumps(save_profile(data)).encode())
            except sqlite3.Error:
                return self.send_error(500)
        if self.path == "/config":
            try:
                return self.send_data(json.dumps(save_config(data)).encode())
            except OSError:
                return self.send_error(500)
        rid = data.get("id")
        if rid is not None and type(rid) is not int:
            raise ValueError
        with closing(open_db(DB)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if rid is not None:
                row=db.execute("SELECT payload FROM records WHERE id=?", (rid,)).fetchone()
                if not row:
                    return self.send_error(404)
                previous=json.loads(row[0])
                version=previous.get("version",1)
                if data.get("version",1)!=version:
                    return self.send_error(409)
            if data.get("delete") is True:
                db.execute("DELETE FROM record_history WHERE record_id=?", (rid,))
                result = db.execute("DELETE FROM records WHERE id=?", (rid,))
            else:
                fields = {k:data[k].strip() for k in ("title","body","kind","date","mine","team")}
                fields["polished"] = data.get("polished","").strip()
                fields["skills"] = data.get("skills","").strip()
                if not all(fields[k] for k in ("title","body","kind","date")):
                    raise ValueError
                now=datetime.now().astimezone().isoformat(timespec="seconds")
                if rid is not None:
                    if all(previous.get(k,"")==v for k,v in fields.items()):
                        return self.send_data(b'{}')
                    db.execute("INSERT INTO record_history VALUES(?,?,?,?)",(rid,version,now,row[0]))
                fields.update(version=1 if rid is None else version+1,updatedAt=now)
                payload = json.dumps(fields, ensure_ascii=False)
                if rid is None:
                    result = db.execute("INSERT INTO records(payload) VALUES (?)", (payload,))
                else:
                    result = db.execute("UPDATE records SET payload=? WHERE id=?", (payload,rid))
            if result.rowcount != 1:
                return self.send_error(404)
        self.send_data(b'{}')


class LocalServer(ThreadingHTTPServer):
    def server_bind(self):
        # On Windows SO_REUSEADDR can silently route new UI requests to an old process.
        if os.name == "nt":
            self.allow_reuse_address = False
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


if __name__ == "__main__":
    if not (DIST / "index.html").exists():
        raise SystemExit("请先运行 npx vite build")
    init_db()
    server = LocalServer((HOST,PORT), Handler)
    print(ORIGIN, flush=True)
    if not os.getenv("A_NO_OPEN"):
        webbrowser.open(ORIGIN)
    server.serve_forever()
