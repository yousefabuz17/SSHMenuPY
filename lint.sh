#!/usr/bin/env bash

set -euo pipefail

uv run --with=ruff ruff check . --fix && uv run --with=black black .