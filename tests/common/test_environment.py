"""環境変数の名前の移り（ADR 0075・#445）：EVERTOME_* を読み、移るあいだは TEXTBOOK_* も読む。"""

import logging

from evertome.common.environment import setting


def test_new_name_is_read():
    assert setting("BOOKS_DIR", {"EVERTOME_BOOKS_DIR": "/new"}) == "/new"


def test_new_name_wins_over_the_legacy_one():
    environ = {"EVERTOME_BOOKS_DIR": "/new", "TEXTBOOK_BOOKS_DIR": "/old"}
    assert setting("BOOKS_DIR", environ) == "/new"


def test_legacy_name_is_still_read_with_a_warning(caplog):
    with caplog.at_level(logging.WARNING):
        assert setting("BOOKS_DIR", {"TEXTBOOK_BOOKS_DIR": "/old"}) == "/old"
    assert "EVERTOME_BOOKS_DIR" in caplog.text


def test_missing_setting_is_none():
    assert setting("BOOKS_DIR", {}) is None
