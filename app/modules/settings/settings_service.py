
from app.database.db import get_connection

def initialize_settings():
    """Create the application settings table if needed."""

    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS app_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL
            )
            
        """)

        connection.execute("""
            INSERT OR IGNORE INTO app_settings (
                setting_key,
                setting_value
            )
            VALUES ('appearance', 'dark')
        """)

        connection.execute("""
            INSERT OR IGNORE INTO app_settings (
                setting_key,
                setting_value
            )
            VALUES ('confirm_before_delete', 'true')
        """)

def get_setting(key, default=None):
    """Retrieve a setting from the database."""

    initialize_settings()

    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT setting_value
            FROM app_settings
            WHERE setting_key = ?
            """,
            (key,)
        ).fetchone()

    return row["setting_value"] if row else default


def save_setting(key, value):
    """Save or update an application setting."""

    initialize_settings()

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO app_settings (setting_key, setting_value)
            VALUES (?, ?)
            ON CONFLICT(setting_key)
            DO UPDATE SET setting_value = excluded.setting_value
            """,
            (key, str(value))
        )
