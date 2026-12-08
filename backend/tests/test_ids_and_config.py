"""UUIDv7 generator and settings tests."""

import time
import uuid

from app.core.config import Settings, get_settings
from app.core.ids import uuid7


def test_uuid7_version_and_variant():
    u = uuid7()
    assert u.version == 7
    assert u.variant == uuid.RFC_4122


def test_uuid7_time_ordered():
    first = uuid7()
    time.sleep(0.002)
    second = uuid7()
    assert first.int < second.int


def test_uuid7_unique():
    assert len({uuid7() for _ in range(1000)}) == 1000


def test_settings_defaults():
    s = Settings(_env_file=None)
    assert s.environment == "local"
    assert s.docs_enabled is True
    assert s.is_production is False


def test_cors_origin_list_parsing():
    s = Settings(_env_file=None, cors_origins="http://a.com , http://b.com,")
    assert s.cors_origin_list == ["http://a.com", "http://b.com"]


def test_get_settings_cached():
    assert get_settings() is get_settings()
