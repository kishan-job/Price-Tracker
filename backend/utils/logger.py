"""Logging utility with colored console output and file logging."""
import logging
import os
import sys
from datetime import datetime

# Colors for console output
COLORS = {
    "RESET": "\033[0m",
    "RED": "\033[91m",
    "GREEN": "\033[92m",
    "YELLOW": "\033[93m",
    "BLUE": "\033[94m",
    "MAGENTA": "\033[95m",
    "CYAN": "\033[96m",
}


class ColoredFormatter(logging.Formatter):
    """Custom formatter adding colors to log levels."""

    LEVEL_COLORS = {
        logging.DEBUG: COLORS["BLUE"],
        logging.INFO: COLORS["GREEN"],
        logging.WARNING: COLORS["YELLOW"],
        logging.ERROR: COLORS["RED"],
        logging.CRITICAL: COLORS["MAGENTA"],
    }

    def format(self, record):
        color = self.LEVEL_COLORS.get(record.levelno, COLORS["RESET"])
        record.levelname = f"{color}{record.levelname}{COLORS['RESET']}"
        return super().format(record)


def setup_logger(name: str = "ecomtracker", log_dir: str = "logs"):
    """Set up and return the application logger.

    Args:
        name: Logger name.
        log_dir: Directory for log files.

    Returns:
        Configured logger instance.
    """
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, f"app_{datetime.now().strftime('%Y%m%d')}.log")

    logger = logging.getLogger(name)
    if logger.handlers:
        return logger  # Already configured

    # Reconfigure stdout/stderr to UTF-8 so ₹ and other non-ASCII chars
    # don't crash the console handler on Windows (default cp1252).
    for stream in (sys.stdout, sys.stderr):
        try:
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass

    logger.setLevel(logging.DEBUG)

    # Console handler with colors
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(
        ColoredFormatter("%(asctime)s | %(levelname)-8s | %(message)s", datefmt="%H:%M:%S")
    )

    # File handler
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)-8s | %(module)s:%(lineno)d | %(message)s")
    )

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger


# Singleton logger instance
logger = setup_logger()
