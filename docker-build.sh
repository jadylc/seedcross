#!/bin/sh
# Build (and optionally push) the SeedCross Docker image locally.
# Usage:
#   ./docker-build.sh                 # build local image ghcr.io/jadylc/seedcross:latest
#   ./docker-build.sh v1.2.3          # build with an extra version tag
#   PUSH=1 ./docker-build.sh          # push to Docker Hub (requires docker login)
set -e

REPO="${IMAGE_REPO:-lc121a/seedcross}"
TAG="${1:-$(git rev-parse --abbrev-ref HEAD 2>/dev/null | tr '/' '-' || echo latest)}"
SHA="$(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
BUILD_DATE="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"

if [ -n "$1" ]; then
    EXTRA_TAG="-t ${REPO}:$1"
else
    EXTRA_TAG=""
fi

# shellcheck disable=SC2086
docker build \
    -t "${REPO}:latest" \
    -t "${REPO}:${TAG}" \
    -t "${REPO}:sha-${SHA}" \
    ${EXTRA_TAG} \
    --label "org.opencontainers.image.revision=${SHA}" \
    --label "org.opencontainers.image.created=${BUILD_DATE}" \
    --label "org.opencontainers.image.source=https://github.com/jadylc/seedcross" \
    --label "org.opencontainers.image.base.name=python:slim" \
    -f Dockerfile .

if [ "${PUSH:-0}" = "1" ]; then
    docker push "${REPO}:latest"
    docker push "${REPO}:${TAG}"
    docker push "${REPO}:sha-${SHA}"
    if [ -n "$1" ]; then
        docker push "${REPO}:$1"
    fi
fi
