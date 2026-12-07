import logging

import structlog


def configure_logging(level: str = "INFO") -> None:
    """JSON logs to stdout, one object per line"""
    numeric_level = logging.getLevelNamesMapping()[level.upper()]

    logging.basicConfig(
        level=numeric_level, format="%(name)s %(levelname)s %(message)s"
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(ensure_ascii=False),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(numeric_level),
    )
