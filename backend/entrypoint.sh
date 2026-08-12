#!/bin/bash
set -e

# Check if DEBUG environment variable is true
if [ "$DEBUG" = "True" ]; then
  echo "DEBUG is True, installing pip packages..."
  pip install --index-url "$PYPI_MIRROR_URL/simple" -r requirements.txt
else
  echo "DEBUG is not True, skipping pip package installation."
fi

SERVICE="${SERVICE:?SERVICE env is required}"
HOSTNAME="$(hostname)"
INSTANCE_NAME="${INSTANCE_NAME:-${SERVICE}-${HOSTNAME}}"

case "$SERVICE" in
  back)
    echo "=== Running service: backend, instance name: ${INSTANCE_NAME} ==="
    python3 manage.py collectstatic --noinput
    python3 manage.py migrate --noinput
    # python3 manage.py checksysteminits

    # if [ "$DEBUG" = "True" ]; then
    #   exec uvicorn solar_monitoring.asgi:application --host 0.0.0.0 --port 8000 --reload
    #   # uvicorn solar_monitoring.asgi:application --host 0.0.0.0 --port 8000 --reload
    # else
    #   exec uvicorn solar_monitoring.asgi:application --host 0.0.0.0 --port 8000
    # fi

    python3 manage.py runserver 0.0.0.0:8000
    ;;

  celery-worker)
    echo "=== Running SERVICE: celery-worker instance name: ${INSTANCE_NAME} ==="
    exec celery -A solar_monitoring worker \
        --loglevel=info \
        -n "${INSTANCE_NAME}@%h"
    ;;

  celery-beat)
    echo "=== Running SERVICE: celery-beat instance name: ${INSTANCE_NAME} ==="
    exec celery -A solar_monitoring beat \
        --loglevel=info
    ;;

  ingest-worker)
    echo "=== Running service: ingest-worker, instance name: ${INSTANCE_NAME} ==="
    exec python manage.py run_ingest_worker --name "$INSTANCE_NAME"
    ;;

  side-worker)
    echo "=== Running service: side-worker, instance name: ${INSTANCE_NAME} ==="
    exec python manage.py run_side_effects_worker --name "$INSTANCE_NAME"
    ;;

  *)
    echo "Error: Unknown SERVICE='$SERVICE'"
    exit 1
    ;;
esac
