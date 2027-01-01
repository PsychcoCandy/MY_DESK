import pytest

from app.database import db
from app.modules.settings import settings_service


@pytest.fixture
def settings_database(tmp_path, monkeypatch):
    database_path = tmp_path / "test_settings.db"

    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)


def test_initialize_settings_creates_table_and_defaults(
    settings_database,
):
    settings_service.initialize_settings()

    assert settings_service.get_setting("appearance") == "dark"
    assert settings_service.get_setting("confirm_before_delete") == "true"


def test_initialize_settings_preserves_existing_values(
    settings_database,
):
    settings_service.save_setting("appearance", "light")
    settings_service.save_setting("startup_page", 2)

    settings_service.initialize_settings()

    assert settings_service.get_setting("appearance") == "light"
    assert settings_service.get_setting("startup_page") == "2"


def test_get_setting_returns_default_when_key_is_missing(
    settings_database,
):
    assert settings_service.get_setting("missing_key") is None
    assert settings_service.get_setting("startup_page", "0") == "0"


def test_save_setting_inserts_and_updates_values(
    settings_database,
):
    settings_service.save_setting("startup_page", 1)
    assert settings_service.get_setting("startup_page") == "1"

    settings_service.save_setting("startup_page", 2)
    assert settings_service.get_setting("startup_page") == "2"
