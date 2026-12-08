#!/usr/bin/env bash
# count.sh FILE: the same count, for a shell.
set -eu
wc -l < "$1"
