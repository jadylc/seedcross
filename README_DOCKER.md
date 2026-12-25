# Seedcross - 外站辅种软件 (No Login Version)
# All @login_required decorators removed, supports env var pre-configuration

## Automated Image Build (GitHub Actions)

`.github/workflows/docker-image.yml` builds a multi-arch (`linux/amd64`, `linux/arm64`) image with Buildx and pushes it automatically:

- Always to `ghcr.io/jadylc/seedcross` (using the built-in `GITHUB_TOKEN`)
- Also to Docker Hub `lc121a/seedcross` once `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` are added to **Settings → Secrets and variables → Actions**
- Push to `main` → `:latest`, `:main`, `:sha-<short>`
- Push tag `vX.Y.Z` → additionally `:X.Y.Z` and `:X.Y`
- Pull request / manual `workflow_dispatch` → build only (no push)

Trigger manually via **Actions → Build and Push Docker Image → Run workflow**, or simply push a commit/tag to `main`.

Pull the prebuilt image:

```sh
docker pull lc121a/seedcross:latest       # Docker Hub (when secrets are configured)
docker pull ghcr.io/jadylc/seedcross:latest
```

## Quick Start (Local Build)

```sh
./docker-build.sh                 # build local image lc121a/seedcross:latest
PUSH=1 ./docker-build.sh v1.0.0   # build and push (docker login first)
IMAGE_REPO=ghcr.io/jadylc/seedcross ./docker-build.sh
```

Legacy manual build/push to Docker Hub still works:

```sh
docker build -t lc121a/seedcross:latest .
docker push lc121a/seedcross:latest
```

## Docker Run (with pre-configured settings)

```sh
docker run -d --name seedcross \
  -v /path/to/db:/code/seedcross/db \
  -p 8019:8019 \
  -e SC_CLIENT_TYPE=qb \
  -e SC_CLIENT_HOST=192.168.1.100 \
  -e SC_CLIENT_PORT=8080 \
  -e SC_CLIENT_USERNAME=admin \
  -e SC_CLIENT_PASSWORD=secret \
  -e SC_JACKETT_URL=http://192.168.1.100:9117/ \
  -e SC_JACKETT_API_KEY=your-api-key-here \
  -e SC_INCLUDE_CJK=true \
  -e SC_FC_COUNT=100 \
  -e SC_FC_INTERVAL=10 \
  lc121a/seedcross:latest
```

## Docker Compose

```yaml
version: "3"
services:
  seedcross:
    container_name: seedcross
    build: .
    volumes:
      - /path/to/db:/code/seedcross/db
    ports:
      - 8019:8019
    restart: unless-stopped
    environment:
      - SC_CLIENT_TYPE=qb
      - SC_CLIENT_HOST=192.168.1.100
      - SC_CLIENT_PORT=8080
      - SC_CLIENT_USERNAME=admin
      - SC_CLIENT_PASSWORD=secret
      - SC_JACKETT_URL=http://192.168.1.100:9117/
      - SC_JACKETT_API_KEY=your-api-key-here
      - SC_INCLUDE_CJK=true
      - SC_FC_COUNT=100
      - SC_FC_INTERVAL=10
```

## Environment Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `SC_CLIENT_TYPE` | Legacy single-client type: `qb`, `tr`, `de` | `qb` |
| `SC_CLIENT_HOST` | Legacy single-client IP address | `192.168.1.100` |
| `SC_CLIENT_PORT` | Legacy single-client port | `8080` |
| `SC_CLIENT_USERNAME` | Legacy single-client username | `admin` |
| `SC_CLIENT_PASSWORD` | Legacy single-client password | `secret` |
| `SC_CLIENT_NAME` | Legacy single-client display name | `Default` |
| `SC_CLIENT_<N>_NAME` / `_TYPE` / `_HOST` / `_PORT` / `_USERNAME` / `_PASSWORD` | Indexed multi-client vars (N=1,2,...), override/add named clients | `SC_CLIENT_1_HOST=192.168.1.100`, `SC_CLIENT_2_HOST=192.168.1.101` |
| `SC_JACKETT_URL` | Jackett/Prowlarr URL | `http://192.168.1.100:9117/` |
| `SC_JACKETT_API_KEY` | Jackett/Prowlarr API key | `xxx` |
| `SC_JACKETT_PROWLARR` | 0=Jackett, 1=Prowlarr | `1` |
| `SC_TRACKERS` | Comma-separated tracker IDs | `11,32,59` |
| `SC_CATEGORY_INDEXERS` | Enable category indexers (true/false) | `false` |
| `SC_INDEXER_MOVIE_TV` | Movie/TV tracker IDs | `11,32` |
| `SC_INDEXER_MUSIC` | Music tracker IDs | `33` |
| `SC_INDEXER_EBOOK` | eBook tracker IDs | |
| `SC_INDEXER_AUDIO` | Audio tracker IDs | |
| `SC_INDEXER_OTHER` | Other tracker IDs | |
| `SC_FC_COUNT` | Flow control count limit | `100` |
| `SC_FC_INTERVAL` | Flow control interval (seconds) | `10` |
| `SC_MAX_SIZE_DIFF` | Max size difference (bytes) | `1024000` |
| `SC_INCLUDE_CJK` | Search CJK title (true/false) | `true` |
| `SC_CYCLIC_RELOAD` | Enable cyclic run (true/false) | `false` |
| `SC_RELOAD_INTERVAL_MIN` | Cyclic run interval (minutes) | `1440` |
| `SC_MAP_FROM` | Docker path mapping from | `/downloads` |
| `SC_MAP_TO` | Docker path mapping to | `/volume1/downloads` |

## What's Changed from Original

1. **Removed `@login_required`** - no more login required on every page load
2. **Environment variable support** - pre-configure all settings via `SC_*` env vars at container startup
3. **Image pushed to `lc121a/seedcross`** instead of `ccf2012/seedcross`
