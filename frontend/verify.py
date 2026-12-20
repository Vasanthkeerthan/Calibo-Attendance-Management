"""Run with the backend virtualenv. Use SQLite by default or the isolated mysql_lab.py fixture."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import uvicorn

frontend = Path(__file__).resolve().parent
backend = frontend.parent / 'backend'
os.chdir(backend)
sys.path.insert(0, str(backend))

with TemporaryDirectory() as folder, socket.socket() as sock:
    folder=str(Path(folder).resolve())
    path = Path(folder) / 'fixture.db'
    mysql = "--mysql" in sys.argv
    if mysql:
        from sqlalchemy.engine import make_url
        url = make_url(os.environ["WEB_API"])
        if (url.host != "127.0.0.1" or url.database != "inc2_web" or url.username != "webapi"
                or os.environ.get("APP_ENV") != "test"):
            raise RuntimeError("Expected the isolated MySQL lab")
    os.environ.update(APP_ENV='test', ACCESS_TOKEN_EXPIRE_MINUTES='60', CORS_ORIGINS='', DATABASE_URL=os.environ['WEB_API'] if mysql else 'sqlite:///' + path.as_posix(),
                      UPLOAD_DIR=folder, JWT_SECRET_KEY=secrets.token_hex(32))
    from app.database import engine, Base, SessionLocal, settings
    from app.main import app
    from app.seed import seed_database
    if not settings.upload_path.samefile(folder) or (not mysql and (engine.url.drivername != 'sqlite' or Path(engine.url.database).resolve() != path.resolve())):
        raise RuntimeError('Test configuration is not isolated')
    if mysql:
        from sqlalchemy import text
        with engine.connect() as conn:
            if engine.url != url or conn.scalar(text("SELECT count(*) FROM users")):
                raise RuntimeError("Expected empty lab fixture")
    else:
        Base.metadata.create_all(engine)
    with SessionLocal() as db:
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            seed_database(db)
        from app.models import User
        from app.security import hash_password
        accounts = {}
        for role in ('admin', 'trainer', 'learner'):
            user = db.query(User).filter_by(role=role).order_by(User.id).first()
            password = secrets.token_urlsafe(24)
            user.password_hash = hash_password(password)
            accounts[role] = dict(email=user.email, password=password)
        db.commit()
    sock.bind(('127.0.0.1', 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level='warning', access_log=False))
    thread = threading.Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
    thread.start()
    try:
        while not server.started and thread.is_alive():
            time.sleep(.1)
        if not server.started:
            raise RuntimeError('Test API failed')
        script='browser.mjs' if any(flag in sys.argv for flag in ('--capture','--scan','--branding')) else 'workflows.mjs'
        browser_env = {key: value for key, value in os.environ.items()
                       if key not in {"DATABASE_URL", "JWT_SECRET_KEY", "WEB_API", "MIGRATION_URL"}}
        subprocess.run(['node',script,str(sock.getsockname()[1]),*sys.argv[1:]],cwd=frontend,check=True,
                       env={**browser_env, 'TEST_ACCOUNTS':json.dumps(accounts)})
    finally:
        server.should_exit = True
        thread.join()
        engine.dispose()
