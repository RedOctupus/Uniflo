import sys
from datetime import datetime

try:
    from loguru import logger as _logger
except ImportError:  # pragma: no cover
    _logger = None

from shared.config.backend_config import PROJECT_ROOT


def define_log_level(print_level="INFO", logfile_level="DEBUG", name: str = None):
    if _logger is None:  # pragma: no cover
        import logging

        logging.basicConfig(level=getattr(logging, print_level.upper(), logging.INFO))
        return logging.getLogger(name or "openuniflo")

    current_date = datetime.now()
    formatted_date = current_date.strftime("%Y%m%d%H%M%S")
    log_name = f"{name}_{formatted_date}" if name else formatted_date

    _logger.remove()
    _logger.add(sys.stderr, level=print_level)
    _logger.add(PROJECT_ROOT / f"logs/{log_name}.log", level=logfile_level)
    return _logger


logger = define_log_level()

__all__ = ["define_log_level", "logger"]
