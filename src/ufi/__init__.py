"""Universal File Intelligence."""

import logging

__version__ = "0.9.0"

# Without a handler, Python would print log records to stderr before the log file exists.
logging.getLogger("ufi").addHandler(logging.NullHandler())
