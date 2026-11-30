"""Disposable API for Chrome acceptance tests. Only synthetic data, no Gemini or Neon."""
import socket
import sys
from threading import Thread
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.main import create_app

if __name__ == "__main__":
    with TemporaryDirectory() as temp, socket.socket() as listener:
        root = Path(temp)
        engine = create_engine("sqlite:///"+(root/"browser.db").as_posix(),
                               connect_args={"check_same_thread":False})
        Base.metadata.create_all(engine)
        app = create_app(Settings(_env_file=None, app_env="test", database_url=None,
            gemini_api_key=None, upload_dir=root, index_dir=root))
        app.state.engine = engine
        app.state.session_factory = sessionmaker(engine, expire_on_commit=False)
        listener.bind(("127.0.0.1",0))
        print(f"TEST_PORT={listener.getsockname()[1]}", flush=True)
        server = uvicorn.Server(uvicorn.Config(app,log_level="warning"))

        def stop_when_parent_closes():
            sys.stdin.read()
            server.should_exit = True

        Thread(target=stop_when_parent_closes, daemon=True).start()
        server.run(sockets=[listener])

