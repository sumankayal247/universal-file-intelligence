"""How much of an untrusted file any extractor may use."""

MAX_READ = 20_000_000  # bytes of a file read for text
MAX_TEXT = 1_000_000  # characters of text kept
MAX_UNPACKED = 50_000_000  # bytes unpacked from one container
MAX_ENTRIES = 2_000  # entries in an archive we list
MAX_DIRECTORY = 5_000_000  # bytes of a ZIP's list of contents
SECONDS = 20  # time for one PDF
