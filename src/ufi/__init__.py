"""Universal File Intelligence."""

import logging

__version__ = "0.1.0"

# Without a handler, Python would print log records to stderr before the log file exists.
logging.getLogger("ufi").addHandler(logging.NullHandler())
