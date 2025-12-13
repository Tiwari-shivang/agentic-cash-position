import logging
from typing import Optional

_LOG_FORMAT = (
    "%(asctime)s %(levelname)s [%(name)s] %(message)s "
    "run_id=%(run_id)s account_id=%(account_id)s"
)


class RunContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "run_id"):
            record.run_id = "-"
        if not hasattr(record, "account_id"):
            record.account_id = "-"
        return True


def get_logger(name: Optional[str] = None) -> logging.Logger:
    logger = logging.getLogger(name or "app")
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(_LOG_FORMAT)
        handler.setFormatter(formatter)
        handler.addFilter(RunContextFilter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger
