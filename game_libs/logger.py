# -*- coding: utf-8 -*-

"""
game_libs.logger
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    Logging system of the game: writes cache/logs/Latest.log (the previous one is archived
    in a dated folder), echoes to the console and keeps errors and fatals in memory for
    the final traceback.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from os import getpid, listdir, makedirs, replace
from os.path import join, getmtime, exists
from threading import current_thread
from time import ctime, localtime
import traceback
import sys

# import config
from . import config

LOG_FOLDER: str = join("cache", "logs")
KEPT_LEVELS: frozenset[str] = frozenset(("Error", "Fatal"))  # kept in memory for traceback()


# ----- LoggerInterrupt class ----- #
class LoggerInterrupt(Exception):
    """
    interruption of program from logger
    """


# ----- Logger class ----- #
class Logger:
    """
    Logger object

    Attributes:
        - log_folder (str): Directory of logs.
        - logs (list[dict[str, str]]): Error and fatal logs of this run.
        - instant_log (bool): Echo every log to the console.
    """
    __slots__ = ("log_folder", "logs", "instant_log", "log_file")

    def __init__(self, folder: str = LOG_FOLDER, instant_log: bool = True) -> None:
        self.log_folder = folder
        self.logs: list[dict[str, str]] = []
        self.instant_log = instant_log
        self.log_file = None
        if not config.LOG:
            return
        makedirs(folder, exist_ok=True)
        latest = join(folder, "Latest.log")
        if exists(latest):
            try:
                year, month, day = localtime(getmtime(latest))[:3]
                date_folder = join(folder, f"{year}-{month}-{day}")
                makedirs(date_folder, exist_ok=True)
                index = len(listdir(date_folder)) + 1
                while exists(join(date_folder, f"{index}.log")):
                    index += 1
                replace(latest, join(date_folder, f"{index}.log"))
            except OSError:  # held or being moved by another instance: log beside it
                latest = join(folder, f"Latest-{getpid()}.log")
        # line buffered: each log reaches the file without an explicit flush
        self.log_file = open(latest, "w", encoding="utf-8", buffering=1)
        self.debug("Logger initialized")

    def _log(self, level: str, message: str) -> dict[str, str] | None:
        if self.log_file is None:
            return None
        log = {"level": level, "time": ctime(), "thread": current_thread().name,
               "message": message}
        if level in KEPT_LEVELS:
            self.logs.append(log)
        line = self.get_strflog(log)
        self.log_file.write(line + "\n")
        if self.instant_log:
            print(line)
        return log

    # ----- Logging methods ----- #
    def debug(self, message: str) -> dict[str, str] | None:
        """Log a debug message (only when config.LOG_DEBUG)."""
        return self._log("Debug", message) if config.LOG_DEBUG else None

    def info(self, message: str) -> dict[str, str] | None:
        """Log an info message."""
        return self._log("Info", message)

    def warning(self, message: str) -> dict[str, str] | None:
        """Log a warning message."""
        return self._log("Warning", message)

    def error(self, message: str) -> dict[str, str] | None:
        """Log an error message."""
        return self._log("Error", message)

    def fatal(self, message: str) -> None:
        """Log a fatal error then stop the program with LoggerInterrupt."""
        self._log("Fatal", message)
        raise LoggerInterrupt

    # ----- Data access methods ----- #
    def get_logs(self, level: str) -> list[dict[str, str]]:
        """Kept logs (errors and fatals) of the given level."""
        return [log for log in self.logs if log["level"] == level]

    @staticmethod
    def get_strflog(log: dict[str, str] | None) -> str:
        """String format of a log."""
        if not log:
            return ""
        return f"[ {log['level']:^7} ][ {log['thread']} ][ {log['time']} ]: {log['message']}"

    def get_last(self, level: str) -> dict[str, str] | None:
        """Last kept log of the given level."""
        return next((log for log in reversed(self.logs) if log["level"] == level), None)

    def save(self) -> None:
        """Close Latest.log."""
        if self.log_file is not None:
            self.log_file.close()

    def traceback(self, tb) -> None:
        """Print the traceback of a fatal, followed by the errors of the run."""
        stacklines = traceback.format_tb(tb)[:-1]
        stacklines[-1] = stacklines[-1].split("\n")[0] + "\n"
        print("Traceback (most recent call last):\n" + "".join(stacklines)
              + self.get_strflog(self.get_last("Fatal")), file=sys.stderr, end="")
        errors = self.get_logs("Error")
        if errors:
            print("\n\nDuring process several errors occurs:\n"
                  + "\n".join(map(self.get_strflog, errors)), file=sys.stderr, end="")
