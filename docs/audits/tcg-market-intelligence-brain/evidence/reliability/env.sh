# source me: env for the lab's own database and Redis db 6
export GOS_DATABASE_URL=${LAB_DB:-postgresql+psycopg://gradeorsell_app:app@localhost:5432/gos_reliability}
export GOS_MIGRATION_DATABASE_URL=${LAB_OWNER:-postgresql+psycopg://gos_owner:owner@localhost:5432/gos_reliability}
export GOS_REDIS_URL=${LAB_REDIS:-redis://localhost:6379/6}
export GOS_ENVIRONMENT=development GOS_REGISTRATION_MODE=open GOS_EXCHANGE_RATES=false GOS_PRICE_PROVIDERS=tcgcsv
export GOS_GRADED_SALES= GOS_PHOTO_DIRECTORY=/tmp/gosrel-photos GOS_LOG_JSON=true
export PYTHONPATH=/home/user/audit/lab/reliability PYTHONDONTWRITEBYTECODE=1 LAB_SOURCE=${LAB_SOURCE:-http://127.0.0.1:8990}
mkdir -p $GOS_PHOTO_DIRECTORY
