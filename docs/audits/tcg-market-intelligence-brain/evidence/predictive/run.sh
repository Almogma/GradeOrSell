#!/bin/bash
# bash run.sh build.py ; bash run.sh audit.py ; ...
export UV_SYSTEM_CERTS=1; unset UV_NATIVE_TLS
cd /home/user/GradeOrSell/apps/api && PYTHONDONTWRITEBYTECODE=1 uv run --with pandas,pyarrow python "/home/user/audit/lab/predictive/$@"
