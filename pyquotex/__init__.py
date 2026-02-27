"""A python wrapper for Quotex API."""
import logging


def _prepare_logging():
    """Prepare logger for module Quotex API."""
    logger = logging.getLogger(__name__)
    # logger.setLevel(logging.DEBUG)
    logger.addHandler(logging.NullHandler())

    websocket_logger = logging.getLogger("websocket")
    websocket_logger.setLevel(logging.WARNING)  # Alterado para WARNING para suprimir debugs e infos
    websocket_logger.addHandler(logging.NullHandler())


_prepare_logging()
