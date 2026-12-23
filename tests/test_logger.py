# -*- coding: utf-8 -*-

"""
tests.test_logger
___________________________________________________________________________________________________
Description:
    The logger starts even when another process holds or moves Latest.log, and never overwrites an
    archived log.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import os
import sys

# import game_libs
from game_libs.logger import Logger

logger_module = sys.modules[Logger.__module__]     # game_libs.logger is the instance


def test_starts_when_latest_is_held(tmp_path) -> None:
    (tmp_path / "Latest.log").write_text("other run", encoding="utf-8")
    with open(tmp_path / "Latest.log", encoding="utf-8"):  # held, as by another game instance
        logger = Logger(str(tmp_path), instant_log=False)
        logger.info("hello")
    assert logger.log_file is not None
    logger.log_file.close()


def test_starts_when_latest_disappears(tmp_path, monkeypatch) -> None:
    latest = tmp_path / "Latest.log"
    latest.write_text("other run", encoding="utf-8")
    real = logger_module.getmtime

    def moved_by_another_instance(path):
        latest.unlink()
        return real(path)

    monkeypatch.setattr(logger_module, "getmtime", moved_by_another_instance)
    logger = Logger(str(tmp_path), instant_log=False)
    logger.info("hello")
    logger.log_file.close()
    assert [p.name for p in tmp_path.glob("Latest-*.log")]


def test_archives_are_never_overwritten(tmp_path) -> None:
    (tmp_path / "Latest.log").write_text("first run", encoding="utf-8")
    Logger(str(tmp_path), instant_log=False).log_file.close()  # archives it as 1.log
    archive = next(p for p in tmp_path.iterdir() if p.is_dir())
    (archive / "3.log").write_text("third", encoding="utf-8")  # 2.log was deleted
    Logger(str(tmp_path), instant_log=False).log_file.close()
    assert (archive / "3.log").read_text(encoding="utf-8") == "third"
    assert len(os.listdir(archive)) == 3
