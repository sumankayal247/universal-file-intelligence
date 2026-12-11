# Experiment 6: dependency audit

**Run:** 2026-12-11, from `prototypes/uv.lock`. Licence, date and size come from the installed
package and PyPI. Size is the unpacked size in the development environment, not the size in a
build. "Ships" means it is needed at run time by the window or the MCP server.

## Findings
- **Licences:** PySide6, Shiboken and Qt are LGPL-3.0 or GPL; releases must include the licence
  and keep the libraries replaceable. PyInstaller is GPL with an exception that allows
  distributing the apps it builds. The other packages that ship have permissive licences.
- **The MCP SDK brings a web stack** (Starlette, Uvicorn, httpx2, cryptography and others) even
  when only STDIO is used. Check its effect on build size in Phase 8.
- **PyPI lists no advisories** for any locked version. PyPI does not cover flaws in Qt's own C++
  code, which are below.

## Qt security advisories
Found by web search on 2026-12-11. Confirm each against qt.io before acting on it.

| Advisory | Part | 6.9.3 affected | Fixed in |
|---|---|---|---|
| [CVE-2026-95620](https://www.qt.io/blog/security-advisory-cve-2026-95620) | Network, HTTP/2 client | yes | 6.11.3 |
| [CVE-2026-105946](https://www.qt.io/blog/security-advisory-cve-2026-105946) | Network, NTLM | yes | 6.8.10, 6.11.3 |
| [CVE-2026-76151](https://www.qt.io/blog/security-advisory-cve-2026-76151) | Network, HTTP cache header | yes | 6.8.9, 6.11.2 |
| [CVE-2026-116337](https://www.qt.io/blog/security-issue-cve-2026-116337) | Network, HTTP response | check | see advisory |
| [SVG marker handling](https://www.qt.io/blog/security-advisory-type-confusion-and-heap-buffer-overflow-vulnerability-in-qt-svg-marker-handling) (CVE-2026-6210) | SVG | yes | 6.8.8, 6.11.1 |

A [Tenable summary](https://www.tenable.com/plugins/nessus/374146) groups several of these. The
search also reported SVG blur and XML reader denial-of-service issues affecting 6.9.

**What this means:** 6.9 gets no further free fixes. PyPI has no PySide6 6.8 release after
6.8.3, and 6.11.3 needs glibc 2.34. So the compatibility floor of 2.28 and a patched Qt cannot
both be had from PyPI's builds.

**Exposure today:** UFI makes no network requests, which keeps the Network flaws out of reach
as long as that stays true. The trimmed builds no longer include the SVG and PDF image readers. They still include other Qt
plugins, such as the VNC platform, which can open a network listener if a user selects it.
`libQt6Svg` (used by a window decoration) and `libQt6Network` (linked by other Qt parts) are
still bundled. File content must never be handed to Qt's parsers.

## Packages
| Package | Purpose | Licence | Released | MB | Ships | PyPI advisories |
|---|---|---|---|---:|---|---|
| altgraph 0.17.5 | Python graph (network) package | MIT | 2025-11-21 | 0.1 | no | none listed |
| annotated-types 0.8.0 | Reusable constraint types to use with typing.Annotated | MIT | 2026-07-23 | 0.0 | yes | none listed |
| anyio 4.16.0 | High-level concurrency and networking framework on top of as | MIT | 2026-11-01 | 0.6 | yes | none listed |
| attrs 26.1.0 | Classes Without Boilerplate | MIT | 2026-03-19 | 0.2 | yes | none listed |
| cffi 2.1.1 | Foreign Function Interface for Python calling C code. | MIT-0 | 2026-08-03 | 0.7 | yes | none listed |
| click 8.5.1 | Composable command line interface toolkit | BSD-3-Clause | 2026-11-06 | 0.5 | yes | none listed |
| cryptography 51.0.1 | cryptography is a package which provides cryptographic recip | Apache-2.0 OR BSD-3-Clause | 2026-12-04 | 15.5 | yes | none listed |
| h11 0.16.0 | A pure-Python, bring-your-own-I/O implementation of HTTP/1.1 | MIT | 2025-04-24 | 0.1 | yes | none listed |
| httpcore2 2.18.1 | A minimal low-level HTTP client. | BSD-3-Clause | 2026-12-07 | 0.3 | yes | none listed |
| httpx2 2.18.1 | The next generation HTTP client. | BSD-3-Clause | 2026-12-07 | 0.4 | yes | none listed |
| idna 3.22 | Internationalized Domain Names in Applications (IDNA) | BSD-3-Clause | 2026-12-10 | 0.3 | yes | none listed |
| iniconfig 2.3.1 | brain-dead simple config-ini parsing | MIT | 2026-10-06 | 0.0 | no | none listed |
| jsonschema 4.26.0 | An implementation of JSON Schema validation for Python | MIT | 2026-01-07 | 0.5 | yes | none listed |
| jsonschema-specifications 2025.9.1 | The JSON Schema meta-schemas and vocabularies, exposed as a  | MIT | 2025-09-08 | 0.0 | yes | none listed |
| mcp 2.3.0 | Model Context Protocol SDK | MIT | 2026-10-02 | 1.2 | yes | none listed |
| mcp-types 2.3.0 | Model Context Protocol wire types | MIT | 2026-10-02 | 0.4 | yes | none listed |
| opentelemetry-api 1.46.1 | OpenTelemetry Python API | Apache-2.0 | 2026-12-04 | 0.2 | yes | none listed |
| packaging 26.4 | Core utilities for Python packages | Apache-2.0 OR BSD-2-Clause | 2026-11-23 | 0.5 | no | none listed |
| pluggy 1.7.0 | plugin and hook calling mechanisms for python | MIT | 2026-10-15 | 0.1 | no | none listed |
| pycparser 3.12 | C parser in Python | BSD-3-Clause | 2026-10-22 | 0.3 | yes | none listed |
| pydantic 2.14.4 | Data validation using Python type hints | MIT | 2026-11-19 | 2.0 | yes | none listed |
| pydantic-core 2.50.5 | Core functionality for Pydantic validation and serialization | MIT | 2026-11-19 | 5.4 | yes | none listed |
| pygments 2.21.0 | Pygments is a syntax highlighting package written in Python. | BSD-2-Clause | 2026-08-17 | 4.6 | no | none listed |
| pyinstaller 6.22.3 | PyInstaller bundles a Python application and all its depende | GPLv2-or-later with a special exception  | 2026-09-12 | 1.9 | no | none listed |
| pyinstaller-hooks-contrib 2026.11 | Community maintained hooks for PyInstaller | Apache Software License; GNU General Public License v2 (GPLv2) | 2026-12-07 | 0.8 | no | none listed |
| pyjwt 2.15.1 | JSON Web Token implementation in Python | MIT | 2026-09-28 | 0.1 | yes | none listed |
| pyside6 6.9.3 | Python bindings for the Qt cross-platform application and UI | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0 | 2025-09-30 | 4.8 | yes | none listed |
| pyside6-addons 6.9.3 | Python bindings for the Qt cross-platform application and UI | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0 | 2025-09-30 | 420.3 | yes | none listed |
| pyside6-essentials 6.9.3 | Python bindings for the Qt cross-platform application and UI | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0 | 2025-09-30 | 278.6 | yes | none listed |
| pytest 9.2.0 | pytest: simple powerful testing with Python | MIT | 2026-10-27 | 1.4 | no | none listed |
| python-multipart 0.0.34 | A streaming multipart parser for Python | Apache-2.0 | 2026-11-16 | 0.1 | yes | none listed |
| referencing 0.37.0 | JSON Referencing + Python | MIT | 2025-10-13 | 0.1 | yes | none listed |
| rpds-py 2026.9.1 | Python bindings to Rust's persistent data structures (rpds) | MIT | 2026-10-04 | 1.1 | yes | none listed |
| setuptools 84.2.1 | Most extensible Python build backend with support for C/C++  | MIT | 2026-10-20 | 3.0 | no | none listed |
| shiboken6 6.9.3 | Python/C++ bindings helper module | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0 | 2025-09-30 | 0.5 | yes | none listed |
| sse-starlette 3.7.1 | SSE plugin for Starlette | BSD-3-Clause | 2026-11-22 | 0.1 | yes | none listed |
| starlette 1.10.0 | The little ASGI library that shines. | BSD-3-Clause | 2026-10-24 | 0.3 | yes | none listed |
| truststore 0.10.5 | Verify certificates using native system trust stores | MIT | 2026-10-12 | 0.1 | yes | none listed |
| typing-extensions 4.16.0 | Backported and Experimental Type Hints for Python 3.9+ | PSF-2.0 | 2026-07-02 | 0.2 | yes | none listed |
| typing-inspection 0.4.5 | Runtime typing introspection tools | MIT | 2026-11-04 | 0.1 | yes | none listed |
| uvicorn 0.56.0 | The lightning-fast ASGI server. | BSD-3-Clause | 2026-12-07 | 0.3 | yes | none listed |
