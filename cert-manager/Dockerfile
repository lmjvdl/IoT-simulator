ARG DOCKER_IMAGE_REGISTRY=docker.io
FROM ${DOCKER_IMAGE_REGISTRY}/library/alpine:3.23

ARG APK_MIRROR_URL=https://dl-cdn.alpinelinux.org/alpine
RUN echo "${APK_MIRROR_URL}/v3.23/main" > /etc/apk/repositories && \
    echo "${APK_MIRROR_URL}/v3.23/community" >> /etc/apk/repositories

RUN apk add --no-cache openssl

WORKDIR /app
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

ENTRYPOINT ["/app/entrypoint.sh"]