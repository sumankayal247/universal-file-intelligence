# Market research

**Date:** 2026-12-24. Based on a short web search plus general knowledge of these tools; it is
a positioning note, not a feature-by-feature test. Check the projects before quoting it.

## Tools people use today on Linux

| Tool | Does well | What a new user still lacks |
|---|---|---|
| [Baobab](https://alternativeto.net/software/baobab/?platform=linux) (GNOME Disk Usage Analyzer) | Simple usage view, preinstalled on many systems | Duplicates, search, guidance on what to do next |
| Filelight (KDE), QDirStat | Sunburst or treemap of space | The same, and QDirStat is aimed at experienced users |
| [Czkawka / Krokiet](https://github.com/qarmin/czkawka) | Fast duplicates, similar images and videos, broken files | Storage map, content search; many tools and options for a newcomer |
| dupeGuru | Duplicate and look-alike finding | Only duplicates |
| [FSearch](https://itsfoss.com/linux-gui-search-tools/) | Very fast file-name search | Contents, sizes of folders, cleanup |
| Recoll, DocFetcher | Powerful full-text search | Query syntax to learn; nothing about storage |
| [BleachBit](https://www.bleachbit.org/news/bleachbit-604) | Clears caches and traces | Permanent deletion; recent releases fixed data-loss risks |

On Windows and macOS, WizTree, TreeSize, DaisyDisk and commercial "cleaners" set the bar for
a clear visual map and one obvious next step.

## Where UFI fits

1. **One app for the whole question** "what is this, where did my space go, what can I move":
   map, duplicates, review lists, search, organizing.
2. **Plain language** instead of filter dialogs or query syntax, with the interpretation shown.
3. **Nothing permanent.** Bin and rename only, preview first, one-click undo, one copy of a
   duplicate always kept. No "safe to delete" claims.
4. **Agent-ready on the person's terms:** an MCP server that is off by default and can only
   propose changes.
5. **Offline,** no account, no telemetry.

## Honest gaps against the field

- Czkawka finds similar videos and music, broken files and empty folders; UFI does not yet.
- Recoll reads many more document formats.
- FSearch and Recoll watch for changes or update indexes on a schedule; UFI scans on request.
- QDirStat and Filelight can inspect whole system disks as root; UFI never asks for root.
- UFI has had no testing with non-technical users yet.

## Sensible next features

Empty-folder review, scheduled or watched rescans, video length and similarity (optional
FFmpeg), more document formats, translations, Flatpak packaging.
