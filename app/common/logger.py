"""
Generic logging module with pluggable backends.

The logger uses an abstract interface so the underlying mechanism
(file, console, cloud, etc.) can be swapped without changing calling code.

Usage:
    from app.common.logger import get_logger
    
    logger = get_logger(__name__)
    logger.info("Processing started")
    logger.error("Something failed", exc_info=True)
"""

from __future__ import annotations

import logging
import sys
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional


class LoggerBackend(ABC):
    """Abstract base for logging backends."""
    
    @abstractmethod
    def debug(self, message: str, **kwargs) -> None:
        pass
    
    @abstractmethod
    def info(self, message: str, **kwargs) -> None:
        pass
    
    @abstractmethod
    def warning(self, message: str, **kwargs) -> None:
        pass
    
    @abstractmethod
    def error(self, message: str, **kwargs) -> None:
        pass
    
    @abstractmethod
    def critical(self, message: str, **kwargs) -> None:
        pass


class FileLogger(LoggerBackend):
    """File-based logging backend using Python's logging module."""
    
    def __init__(
        self, 
        name: str, 
        log_file: Optional[Path] = None,
        level: int = logging.DEBUG,
        log_to_console: bool = True,
    ):
        self._logger = logging.getLogger(name)
        self._logger.setLevel(level)
        
        # Avoid duplicate handlers
        if self._logger.handlers:
            return
        
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        
        # Console handler
        if log_to_console:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(level)
            console_handler.setFormatter(formatter)
            self._logger.addHandler(console_handler)
        
        # File handler
        if log_file:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_file, encoding="utf-8")
            file_handler.setLevel(level)
            file_handler.setFormatter(formatter)
            self._logger.addHandler(file_handler)
    
    def debug(self, message: str, **kwargs) -> None:
        self._logger.debug(message, **kwargs)
    
    def info(self, message: str, **kwargs) -> None:
        self._logger.info(message, **kwargs)
    
    def warning(self, message: str, **kwargs) -> None:
        self._logger.warning(message, **kwargs)
    
    def error(self, message: str, **kwargs) -> None:
        self._logger.error(message, **kwargs)
    
    def critical(self, message: str, **kwargs) -> None:
        self._logger.critical(message, **kwargs)


# --- Configuration ---

_LOG_FILE: Optional[Path] = Path("logs/app.log")
_LOG_LEVEL: int = logging.DEBUG
_LOG_TO_CONSOLE: bool = True
_BACKEND_CLASS = FileLogger  # Swap this to change logging backend


def configure_logging(
    log_file: Optional[Path] = None,
    level: int = logging.DEBUG,
    log_to_console: bool = True,
    backend_class: type = FileLogger,
) -> None:
    """
    Configure global logging settings.
    
    Call this at application startup to customize logging behavior.
    """
    global _LOG_FILE, _LOG_LEVEL, _LOG_TO_CONSOLE, _BACKEND_CLASS
    _LOG_FILE = log_file
    _LOG_LEVEL = level
    _LOG_TO_CONSOLE = log_to_console
    _BACKEND_CLASS = backend_class


def get_logger(name: str) -> LoggerBackend:
    """
    Get a logger instance for the given module name.
    
    Args:
        name: Usually __name__ of the calling module
        
    Returns:
        A logger backend instance
    """
    return _BACKEND_CLASS(
        name=name,
        log_file=_LOG_FILE,
        level=_LOG_LEVEL,
        log_to_console=_LOG_TO_CONSOLE,
    )
