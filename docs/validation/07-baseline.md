# Experiment 7: baseline hardware and datasets

**Run:** 2026-12-11.

## Machine
AMD Ryzen 3 7320U (8 threads), 7 GB RAM, Samsung 512 GB NVMe SSD, Ubuntu 24.04.5, kernel
7.0.0-44, Python 3.12, desktop session in use during the run (about 4 GB already occupied).

## Datasets
`prototypes/datasets/generate.py DEST COUNT` writes the same files for the same seed: random
bytes of 100 to 8,000 bytes, 100 per folder, about 10% copies. Stored in `~/.cache/ufi-datasets/`.

| Files | Content | On disk (MiB) | Duplicate groups |
|---:|---:|---:|---:|
| 1,000 | 4 MB | 5.9 | 108 |
| 100,000 | 406 MB | 588 | 1,000 |

## Timings (seconds)

| Files | Step | Run 1 | Run 2 | Run 3 |
|---:|---|---:|---:|---:|
| 1,000 | scan | 0.004 | 0.006 | 0.004 |
| 1,000 | find duplicates | 0.026 | 0.007 | 0.005 |
| 100,000 | scan | 0.42 | 0.44 | 0.43 |
| 100,000 | find duplicates | 6.0 | 3.7 | 2.1 |

**Treat these as rough.** The reviewer re-ran the 100,000 file duplicate search and got 11.5 s.

**Limits:** none of these is a true cold-cache run (the files had just been written and caches
were not dropped), so real first scans will be slower. All files are small, so this measures
per-file overhead, not large-file read speed. HDD and removable drives were not tested.
