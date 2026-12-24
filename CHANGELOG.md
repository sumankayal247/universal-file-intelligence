# Changelog

## 0.9.0 — first Linux release candidate

- Desktop app with a glass look, light and dark themes: Home, Storage map, Duplicates,
  Clean up, Search, Organize, History, Assistants and Settings.
- Plain-language search over names, sizes, dates, kinds and document text.
- Move to Bin and organize, always previewed, with history and undo.
- MCP server for local AI assistants: off by default, can only propose changes.
- Command line: `search`, `trash`, `history`, `apply`, `undo`, `reject`, `mcp`, `call`.
- `.deb` and portable `.tar.xz` packages; PDF text and look-alike pictures included.

### Known limitations

- Linux x86-64 only. Windows is not supported yet.
- Not yet tried on Linux Mint or antiX hardware, under a real Wayland or X11 desktop session
  by a person, with a screen reader, or with non-technical users.
- The legacy build (glibc 2.28 to 2.33) uses Qt 6.9.3, which has published flaws in parts UFI
  does not use (see docs/validation/06-dependencies.md).
- Files are only changed on the drive they are on; a drive without a writable Bin refuses.
- UFI does not rescan by itself; press "Look again".
- No video or music similarity, and no video metadata.
