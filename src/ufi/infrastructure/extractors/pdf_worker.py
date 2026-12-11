"""Reads one PDF from standard input in its own process, so that it can be stopped.

Prints a JSON object: {"status": ..., "text": ...}.
"""

import io
import json
import logging
import sys


def main(max_text: int) -> None:
    if sys.platform != "win32":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (1_500_000_000, 1_500_000_000))
    logging.disable(logging.CRITICAL)
    from pypdf import PdfReader

    status, parts, length = "done", [], 0
    try:
        reader = PdfReader(io.BytesIO(sys.stdin.buffer.read()))
        if reader.is_encrypted and not reader.decrypt(""):
            status = "encrypted"
        else:
            for page in reader.pages:
                text = page.extract_text()
                parts.append(text)
                length += len(text)
                if length > max_text:
                    status = "partial"
                    break
    except MemoryError:
        status = "too_large"
    except Exception:  # a broken PDF can fail in many ways
        status = "damaged"
    print(json.dumps({"status": status, "text": "\n".join(parts)[:max_text]}))


if __name__ == "__main__":
    main(int(sys.argv[1]))
