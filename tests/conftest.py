"""Global test fixtures -- keeps module-level state from leaking between tests."""

import json

import pytest

from kage import context, runtime, webapi
from kage.config import Config
from kage.store import Store


@pytest.fixture(autouse=True)
def _reset_server_bind():
    context._server_bind = None
    yield
    context._server_bind = None


@pytest.fixture(autouse=True)
def _reset_quota_cache():
    webapi._QUOTA_CACHE.clear()
    yield
    webapi._QUOTA_CACHE.clear()


@pytest.fixture(autouse=True)
def _isolate_kage_home(tmp_path, monkeypatch):
    home_dir = tmp_path / "_autouse_kage_home"
    home_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(runtime, "config", Config(home_dir))


@pytest.fixture
def webapi_home(tmp_path, monkeypatch):
    home = tmp_path / "kage_home"
    memory_dir = home / "memory"
    index_dir = home / "indexes"
    memory_dir.mkdir(parents=True)
    index_dir.mkdir(parents=True)
    db_path = index_dir / "kage.db"
    config_path = home / "config.json"
    config_path.write_text(json.dumps({}))
    store = Store(db_path)
    store.init_schema()
    monkeypatch.setattr(runtime, "store", store)
    monkeypatch.setattr(webapi, "KAGE_HOME", home)
    monkeypatch.setattr(webapi, "MEMORY_DIR", memory_dir)
    monkeypatch.setattr(webapi, "INDEX_DIR", index_dir)
    monkeypatch.setattr(webapi, "DB_PATH", db_path)
    monkeypatch.setattr(webapi, "CONFIG_PATH", config_path)
    return {
        "home": home,
        "memory_dir": memory_dir,
        "db_path": db_path,
        "store": store
    }
