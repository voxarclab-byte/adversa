import psycopg
from psycopg.rows import dict_row

from redteam.settings import get_settings


def connect(url: str | None = None):
    settings = get_settings()
    return psycopg.connect(url or settings.database_url, row_factory=dict_row)
