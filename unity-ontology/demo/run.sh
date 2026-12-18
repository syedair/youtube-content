#!/usr/bin/env bash
# Run one of this folder's scripts with the right libraries: ./run.sh generate.py
cd "$(dirname "$0")" && exec uv run --no-project --python 3.12 --with duckdb==2.0.1 --with pyyaml --with "pyiceberg[pyarrow]" --with deltalake --with "unitycatalog-knowledge @ git+https://github.com/unitycatalog/unitycatalog.git@b71d00c6#subdirectory=ai/knowledge" python -W ignore "$@"
