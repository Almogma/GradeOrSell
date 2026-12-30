export GOS_DATABASE_URL=postgresql+psycopg://gradeorsell_app:app@localhost:5432/gos_test_grading
export GOS_MIGRATION_DATABASE_URL=postgresql+psycopg://gos_owner:owner@localhost:5432/gos_test_grading
export GOS_REDIS_URL=redis://localhost:6379/3 GOS_ENVIRONMENT=test PYTHONDONTWRITEBYTECODE=1 GOS_PHOTO_DIRECTORY=/tmp/gos-gr-photos
export GOS_PRICE_PROVIDERS=tcgcsv GOS_GRADED_SALES=assetra
