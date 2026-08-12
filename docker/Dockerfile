
ARG DOCKER_IMAGE_REGISTRY=docker.io
FROM ${DOCKER_IMAGE_REGISTRY}/library/python:3.12-alpine3.23

LABEL maintainer="Hossein Radmard <iranradmard1@gmail.com>" \
      tier="backend" \
      lifecycle="development" \
      update="2026-06-07"

ARG APK_MIRROR_URL=https://dl-cdn.alpinelinux.org/alpine
RUN echo "${APK_MIRROR_URL}/v3.23/main" > /etc/apk/repositories && \
    echo "${APK_MIRROR_URL}/v3.23/community" >> /etc/apk/repositories

RUN apk update && \
    apk upgrade && \
    apk add --no-cache \
    curl \
    gcc \
    musl-dev 

WORKDIR /app/django

COPY backend/requirements.txt .

ARG PYPI_MIRROR_URL=https://pypi.org
RUN pip install --index-url ${PYPI_MIRROR_URL}/simple --upgrade pip setuptools wheel pyarmor && \
    pip wheel --index-url ${PYPI_MIRROR_URL}/simple --no-cache-dir --wheel-dir /wheels -r requirements.txt && \
    pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt

COPY --chmod=751 backend/entrypoint.sh .

# COPY backend/ .

EXPOSE 8000
CMD [ "sh" , "./entrypoint.sh" ]
