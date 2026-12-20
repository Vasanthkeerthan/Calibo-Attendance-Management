"""Run with the backend virtualenv. All writes go to a fresh temporary SQLite fixture."""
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
    os.environ.update(APP_ENV='test', ACCESS_TOKEN_EXPIRE_MINUTES='60', CORS_ORIGINS='', DATABASE_URL='sqlite:///' + path.as_posix(),
                      UPLOAD_DIR=folder, JWT_SECRET_KEY=secrets.token_hex(32))
    from app.database import engine, Base, SessionLocal, settings
    from app.main import app
    from app.seed import seed_database
    if engine.url.drivername != 'sqlite' or Path(engine.url.database).resolve() != path.resolve() or not settings.upload_path.samefile(folder):
        raise RuntimeError('Test configuration is not isolated')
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
        subprocess.run(['node',script,str(sock.getsockname()[1]),*sys.argv[1:]],cwd=frontend,check=True,
                       env={**os.environ, 'TEST_ACCOUNTS':json.dumps(accounts)})
    finally:
        server.should_exit = True
        thread.join()
        engine.dispose()
