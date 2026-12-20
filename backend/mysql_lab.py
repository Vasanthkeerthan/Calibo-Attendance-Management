"""Run from backend with the project interpreter. Never accepts a database URL."""
from pathlib import Path
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time

import pymysql

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
binary = os.environ.get("CALIBO_MYSQLD", r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqld.exe")


def run(folder):
    base = Path(folder)
    data = base / "data"
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    args = [binary, "--no-defaults", f"--datadir={data}", "--mysqlx=OFF", "--skip-log-bin",
            "--bind-address=127.0.0.1", f"--port={port}", "--default-time-zone=+00:00",
            "--character-set-server=utf8mb4", "--collation-server=utf8mb4_unicode_ci",
            "--innodb-buffer-pool-size=64M", "--local-infile=OFF", "--secure-file-priv=NULL"]
    subprocess.run(args + ["--initialize-insecure", "--console"], check=True, stderr=subprocess.DEVNULL)
    secret = secrets.token_hex(32)
    init = base / "bootstrap.sql"
    init.write_text(f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{secret}';\n")
    proc = subprocess.Popen(args + [f"--init-file={init}", "--console"], stderr=subprocess.DEVNULL)
    conn = None
    try:
        for _ in range(150):
            if proc.poll() is not None:
                raise RuntimeError("Temporary MySQL did not start")
            try:
                conn = pymysql.connect(host="127.0.0.1", port=port, user="root", password=secret,
                                       connect_timeout=2, autocommit=True)
                break
            except pymysql.Error:
                time.sleep(.2)
        if conn is None:
            raise RuntimeError("Temporary MySQL startup timeout")
        with conn.cursor() as cur:
            cur.execute("SELECT @@datadir,VERSION(),@@sql_mode,@@time_zone,@@character_set_server,"
                        "@@collation_server,@@transaction_isolation,@@bind_address")
            location, *facts = cur.fetchone()
            if not data.samefile(location):
                raise RuntimeError("Wrong instance")
            print(facts, flush=True)
            env = dict(os.environ, APP_ENV="test", JWT_SECRET_KEY=secrets.token_hex(32),
                       ACCESS_TOKEN_EXPIRE_MINUTES="60", CORS_ORIGINS="", UPLOAD_DIR=folder)
            for name in ("fresh", "legacy", "model", "web", "bench", "small", "medium", "dirty", "incomplete", "overlap"):
                db = "inc2_" + name
                cur.execute(f"CREATE DATABASE {db}")
                for kind, grants in (("ddl", "SELECT,INSERT,UPDATE,DELETE,ALTER,CREATE,INDEX,REFERENCES"),
                                     ("api", "SELECT,INSERT,UPDATE,DELETE")):
                    pwd = secrets.token_hex(24)
                    account = name + kind
                    cur.execute(f"CREATE USER '{account}'@'localhost' IDENTIFIED BY %s", (pwd,))
                    cur.execute(f"GRANT {grants} ON {db}.* TO '{account}'@'localhost'")
                    env[name.upper() + "_" + kind.upper()] = (
                        f"mysql+pymysql://{account}:{pwd}@127.0.0.1:{port}/{db}?charset=utf8mb4")
        env["DATABASE_URL"] = env["FRESH_API"]
        subprocess.run([sys.executable, "-m", "pytest", "mysql_cases.py", "-q", "-s", "--tb=line", "--assert=plain"],
                       env=env, check=True)
        if "--browser" in sys.argv:
            env = {k: v for k, v in env.items() if not k.endswith(("_DDL", "_API")) or k == "WEB_API"}
            env["DATABASE_URL"] = env["WEB_API"]
            subprocess.run([sys.executable, "../frontend/verify.py", "--mysql"], env=env, check=True)
    finally:
        if conn:
            try:
                conn.cursor().execute("SHUTDOWN")
            except pymysql.Error:
                pass
            conn.close()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="academy-mysql-") as folder:
        run(folder)
