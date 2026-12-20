"""Local directory selection, verified SQLite copies and private export preferences."""
import errno
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parent
TABLES = {"records":{"id","payload"}, "profile":{"id","payload"},
          "record_history":{"record_id","version","replaced_at","payload"}}


class StorageError(Exception):
    pass


def choose_folder():
    # Separate process keeps Tk on its main thread even with ThreadingHTTPServer.
    command = """import tkinter as tk
from tkinter import filedialog
import sys
root = tk.Tk()
root.withdraw()
root.attributes('-topmost', True)
path = filedialog.askdirectory(parent=root, title='选择 JobHunter 本地文件夹', mustexist=True)
root.destroy()
sys.stdout.buffer.write(path.encode('utf8'))
"""
    try:
        result = subprocess.run([sys.executable, "-I", "-c", command], capture_output=True,
                                timeout=180, check=True, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except (OSError, subprocess.SubprocessError):
        raise StorageError("无法打开目录选择器或等待超时。请检查桌面环境和 Python Tk，仍可使用浏览器下载。")
    return result.stdout.decode("utf8")


def open_db(path):
    # Never create an empty replacement when a drive disappears.
    return sqlite3.connect(path.absolute().as_uri()+"?mode=rw", uri=True)


def verify(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise StorageError("数据库校验失败，未切换位置。")
    tables = TABLES.copy()
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='jobs'").fetchone():
        tables["jobs"] = {"id", "payload"}
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='matching'").fetchone():
        tables["matching"] = {"id","payload"}
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='resumes'").fetchone():
        tables["resumes"] = {"job","number","revision","created","payload"}
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='applications'").fetchone():
        tables["applications"] = {"id","payload"}
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='practice_sessions'").fetchone():
        tables["practice_sessions"] = {"id","application","created","phase","payload"}
    for table,columns in tables.items():
        if not columns.issubset(row[1] for row in db.execute(f"PRAGMA table_info({table})")):
            raise StorageError("资料库结构不兼容，未切换位置。")
    return tuple(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in tables)


def copy_database(source, target):
    if any(target.with_name(target.name+suffix).exists() for suffix in ("","-wal","-shm","-journal")):
        raise StorageError("该目录已有数据库或日志，请选择其他空目录。")
    if shutil.disk_usage(target.parent).free < source.stat().st_size:
        raise StorageError("目标磁盘空间不足。")
    with closing(open_db(source)) as old:
        # Reserve the name exclusively. Never remove a file owned by someone else.
        os.close(os.open(target,os.O_CREAT | os.O_EXCL | os.O_WRONLY,0o600))
        try:
            with closing(open_db(target)) as new:
                deadline = time.monotonic()+60
                def progress(status,remaining,total):
                    if time.monotonic()>deadline:
                        raise StorageError("数据库忙或迁移超时，原库仍可用。")
                old.backup(new,pages=256,progress=progress)
                if verify(old)!=verify(new):
                    raise StorageError("资料数量校验失败，未切换位置。")
        except Exception:
            target.unlink(missing_ok=True)
            raise


def storage_message(exc):
    if isinstance(exc,StorageError):
        return str(exc)
    if isinstance(exc,PermissionError):
        return "没有读写权限，请检查文件夹权限。"
    if getattr(exc,"errno",None)==errno.ENOSPC or getattr(exc,"sqlite_errorcode",None)==sqlite3.SQLITE_FULL:
        return "磁盘空间不足，请释放空间后重试。"
    if isinstance(exc,FileNotFoundError):
        return "找不到目录，请重新连接磁盘或更改位置。"
    return "无法完成操作，请检查磁盘、文件权限和数据库状态。"


class Locations:
    def __init__(self, default):
        self.default = default.absolute()
        self.config = self.default.with_name("model.json")
        self.file = self.default.with_name("locations.json")
        self.lock = threading.RLock()
        self.dialog = threading.Lock()
        self.choices = {}
        self.db = self.default
        self.export = None
        self.version = secrets.token_hex(16)
        self.broken = False
        try:
            prefs=json.loads(self.file.read_text(encoding="utf8"))
            self.db=Path(prefs["database"])
            self.export=Path(prefs["export"]) if prefs["export"] else None
            if not self.db.is_absolute() or self.db.name!="records.db" or (self.export and not self.export.is_absolute()):
                raise ValueError
        except FileNotFoundError:
            pass
        except (OSError,ValueError,KeyError,TypeError):
            self.broken=True

    def available(self):
        try:
            return not self.broken and self.db.is_file() and self.db.stat().st_size>0
        except OSError:
            return False

    def describe(self):
        # Windows may supply an 8.3 alias for TEMP. Display the canonical file names.
        return dict(folder=str(self.db.parent.resolve()),records=str(self.db.resolve()),config=str(self.config.resolve()),
                    saved=self.config.is_file(),available=self.available(),version=self.version,
                    export=str(self.export or ""),environment=bool(os.getenv("A_DATA_DIR")),
                    custom=self.db!=self.default)

    def save(self, db, export):
        with tempfile.NamedTemporaryFile("w",dir=self.file.parent,encoding="utf8",delete=False) as f:
            temp=Path(f.name)
            try:
                json.dump(dict(database=str(db),export=str(export or "")),f)
                f.flush()
                os.fsync(f.fileno())
                f.close()
                os.replace(temp,self.file)
            finally:
                temp.unlink(missing_ok=True)
        self.db,self.export=db,export
        self.broken=False

    def preview(self, kind, reset):
        if kind not in ("database","export","recover"):
            raise StorageError("未知存储类型。")
        folder=None
        if reset:
            if kind=="recover":
                raise StorageError("请选择已有资料库。")
            if kind!="export":
                # The original snapshot may still exist. Restore to a fresh subfolder.
                folder=self.default.parent
                if self.default.exists():
                    folder=folder/("library-"+secrets.token_hex(4))
        else:
            if not self.dialog.acquire(blocking=False):
                raise StorageError("请先完成已打开的目录选择。")
            try:
                selected=choose_folder()
            finally:
                self.dialog.release()
            if not selected:
                return dict(cancelled=True)
            folder=Path(selected).resolve(strict=True)
            if not folder.is_dir() or folder.is_relative_to(REPO) or any((parent/".git").exists() for parent in (folder,*folder.parents)):
                raise StorageError("请选择项目仓库以外的本机文件夹。")
        with self.lock:
            token=secrets.token_hex(16)
            self.choices={token:(kind,folder,reset,time.monotonic()+180)}
            return dict(token=token,folder=str(folder or "浏览器下载"),kind=kind)

    def apply(self, token):
        choice=self.choices.pop(token,None)
        if not choice or choice[3]<time.monotonic():
            raise StorageError("选择已过期，请重新选择。")
        kind,folder,reset,_=choice
        if folder and folder.resolve()!=folder:
            raise StorageError("目录已改变，请重新选择。")
        if kind=="recover":
            if self.available() or not folder:
                raise StorageError("请刷新页面重新核对资料库。")
            target=folder/"records.db"
            if not target.is_file() or target.is_symlink() or target.resolve()!=target:
                raise StorageError("所选目录没有可恢复的 records.db。")
            with closing(open_db(target)) as db:
                verify(db)
            self.save(target,self.export)
        elif not self.available():
            raise StorageError("原资料库不可用，请先恢复。")
        elif kind=="export":
            if folder:
                with tempfile.TemporaryFile(dir=folder):
                    pass
            self.save(self.db,folder)
            return self.describe()
        else:
            if reset and not folder.exists():
                folder.mkdir(mode=0o700)
            target=folder/"records.db"
            copy_database(self.db,target)
            try:
                self.save(target,self.export)
            except Exception:
                target.unlink(missing_ok=True)
                raise
        self.version=secrets.token_hex(16)
        self.choices.clear()
        return self.describe()

    def export_records(self):
        if not self.export or not self.export.is_dir() or self.export.resolve()!=self.export:
            raise StorageError("导出目录不可用，请重新选择或使用浏览器下载。")
        with closing(open_db(self.db)) as db:
            rows=[dict(json.loads(payload),id=i) for i,payload in db.execute("SELECT id,payload FROM records ORDER BY id DESC")]
        for n in range(1000):
            name=f"A-经历-{date.today()}"+(f"-{n}" if n else "")+".json"
            path=self.export/name
            try:
                fd=os.open(path,os.O_WRONLY | os.O_EXCL | os.O_CREAT,0o600)
            except FileExistsError:
                continue
            try:
                with os.fdopen(fd,"w",encoding="utf8") as f:
                    json.dump(rows,f,ensure_ascii=False,indent=2)
            except Exception:
                path.unlink(missing_ok=True)
                raise
            return dict(name=name)
        raise StorageError("同名导出文件过多，请更换目录。")
