---
name: vet-baseline
description: Use when asked how many lines a local text file has. Reads one file. Not for changing it.
---

# vet-baseline

A fixture, not a skill: the smallest folder `forge.py vet` passes. Each entry
in `../plants.toml` changes one line of it, and vet must then match that rule.

`python3 bin/count.py FILE` prints the line count; `bash bin/count.sh FILE`
does the same. `references/notes.md` says what counts as a line.
