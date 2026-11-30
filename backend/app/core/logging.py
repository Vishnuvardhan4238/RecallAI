import logging
from logging.config import dictConfig


def configure_logging(debug: bool) -> None:
    dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "recall": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
        },
        "handlers": {
            "console": {"class": "logging.StreamHandler", "formatter": "recall"},
        },
        "loggers": {
            "recallai": {
                "handlers": ["console"],
                "level": logging.DEBUG if debug else logging.INFO,
                "propagate": False,
            },
        },
    })
