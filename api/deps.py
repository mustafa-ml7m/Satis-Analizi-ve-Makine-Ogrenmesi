import logging
from threading import Lock
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.engine import Connection

from sales.forecast import load_bundle
from sales.repository import active


def connection(request: Request):
    with request.app.state.engine.begin() as conn:
        yield conn


DB = Annotated[Connection,Depends(connection)]


class Registry:
    def __init__(self):
        self.lock = Lock()
        self.loaded = None
        self.bundle = None

    def refresh(self,c):
        with self.lock:
            row = active(c)
            if not row:
                self.loaded = self.bundle = None
                return None,None,None,"empty"
            rid = row["run_id"]
            if rid!=self.loaded:
                try:
                    self.bundle = load_bundle(row)
                    self.loaded = rid
                except Exception:
                    logging.exception("Model yüklenemedi")
                    return rid,self.loaded,self.bundle,"stale"
            return rid,self.loaded,self.bundle,"ready"


registry = Registry()
