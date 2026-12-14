"""
Syncronize with relfinder/logger.h
"""

import os
import sys
from enum import Enum


class LogLevel(Enum):
    NONE    = 0
    ERROR   = 1
    WARNING = 2
    INFO    = 3
    INFO1   = 4 # I'm bullshitting names...
    SIZE    = 5
    DEBUG   = 6

def should_log(level: LogLevel):
    DEBUG = os.getenv("DEBUG")
    if not DEBUG:
        return level == LogLevel.ERROR # Error is automatically logged

    try:
        current_log_level = int(DEBUG)
    except ValueError:
        return False

    return current_log_level >= level.value

def log(level: LogLevel, *args, **kwargs):
    if not should_log(level):
        return

    print(*args, **kwargs, file=sys.stderr)

