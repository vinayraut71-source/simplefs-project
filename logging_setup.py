# logging_setup.py
import logging
def setup_simplefs_logging():
    logging.basicConfig(filename="simplefs.log", level=logging.INFO, format="%(asctime)s % (levelname)s: % (message)s")
    logger = logging.getLogger("simplefs")
    return logger
