cd /home/user/GradeOrSell/apps/api && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/home/user/audit/lab/marketdata/src uv run --with pandas --with pyarrow python "$@" 2> >(grep -v UV_NATIVE >&2)
