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
        """
        Initialize a file-based logger with optional console output.

        Sets up a Python stdlib logger with a structured format:
        timestamp | LEVEL | module:line | message

        Args:
            name: Logger name (typically __name__ of the calling module).
            log_file: Path to write log file. Creates parent dirs if needed.
            level: Minimum log level (default: DEBUG).
            log_to_console: If True, also logs to stdout.
        """
        self._logger = logging.getLogger(name)
        self._logger.setLevel(level)
        
        # Skip handler setup if this logger already has handlers.
        # Prevents duplicate log lines when get_logger() is called
        # multiple times for the same module name.
        if self._logger.handlers:
            return
        
        # Structured log format: "2025-01-15 10:30:00 | INFO     | app.api:42 | msg"
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        
        # Console handler — writes to stdout for local dev visibility
        if log_to_console:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(level)
            console_handler.setFormatter(formatter)
            self._logger.addHandler(console_handler)
        
        # File handler — persists logs to disk for debugging after the fact
        if log_file:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_file, encoding="utf-8")
            file_handler.setLevel(level)
            file_handler.setFormatter(formatter)
            self._logger.addHandler(file_handler)
    
    def debug(self, message: str, **kwargs) -> None:
        """Log a debug-level message (verbose, development use)."""
        self._logger.debug(message, **kwargs)
    
    def info(self, message: str, **kwargs) -> None:
        """Log an info-level message (normal operation milestones)."""
        self._logger.info(message, **kwargs)
    
    def warning(self, message: str, **kwargs) -> None:
        """Log a warning-level message (unexpected but non-fatal)."""
        self._logger.warning(message, **kwargs)
    
    def error(self, message: str, **kwargs) -> None:
        """Log an error-level message (operation failed)."""
        self._logger.error(message, **kwargs)
    
    def critical(self, message: str, **kwargs) -> None:
        """Log a critical-level message (application may crash)."""
        self._logger.critical(message, **kwargs)


# --- Configuration ---

_LOG_FILE: Optional[Path] = Path("logs/app.log")
_LOG_LEVEL: int = logging.DEBUG
_LOG_TO_CONSOLE: bool = True
_BACKEND_CLASS = FileLogger  # change this to switch to a different backend

# Cache logger instances by name to avoid creating duplicate objects.
# Python's logging.getLogger() already returns singletons, but caching
# at this level avoids redundant FileLogger wrapper allocations.
_logger_cache: dict[str, LoggerBackend] = {}


def configure_logging(
    log_file: Optional[Path] = None,
    level: int = logging.DEBUG,
    log_to_console: bool = True,
    backend_class: type = FileLogger,
) -> None:
    """
    Configure global logging settings.
    
    Call this at application startup to customize logging behavior.
    Clears the logger cache so new settings take effect.

    Args:
        log_file: Path to log file
        level: Logging level
        log_to_console: Whether to log to console
        backend_class: Logging backend class
    """
    global _LOG_FILE, _LOG_LEVEL, _LOG_TO_CONSOLE, _BACKEND_CLASS
    _LOG_FILE = log_file
    _LOG_LEVEL = level
    _LOG_TO_CONSOLE = log_to_console
    _BACKEND_CLASS = backend_class
    _logger_cache.clear()


def get_logger(name: str) -> LoggerBackend:
    """
    Get a logger instance for the given module name.
    
    Returns a cached instance if one already exists for this name,
    otherwise creates and caches a new one.
    
    Args:
        name: Usually __name__ of the calling module
        
    Returns:
        A logger backend instance
    """
    if name in _logger_cache:
        return _logger_cache[name]

    logger = _BACKEND_CLASS(
        name=name,
        log_file=_LOG_FILE,
        level=_LOG_LEVEL,
        log_to_console=_LOG_TO_CONSOLE,
    )
    _logger_cache[name] = logger
    return logger

