# The Taktus image: one image, every role, selected at start by TAKTUS_ROLES (ADR-0002).
#
# Built from the repository root:  docker build -f deploy/docker/Dockerfile .
# The build stage installs the project into a virtual environment with uv, from the lock file,
# without the development tools. The runtime stage carries the checkout the environment points
# at — src/, the migrations, the contracts, the examples, the gallery — and nothing else: no build tool, no
# compiler, no secret, and no worker. A worker executes foreign code; the control plane image
# contains none of it, so that a compromised control plane finds no execution primitive ready
# to hand (DEC-0011). Workers have their own images (workers/*/Dockerfile) and are reached
# through the execution port. Nor does it carry a connector: each connector is an image of its
# own (connectors/Dockerfile), reached over MCP, and src/ holds only the port's side of it
# (ADR-0158). tests/architecture holds this file to both.
# Secrets reach the container as files (TAKTUS_*_FILE).
# The web app is built in a stage of its own, from its lock file, and only its static build is
# carried over: the runtime image holds no Node and no package of the web app's (ADR-0063). The
# `api` role serves it under `{prefix}/app/`.

FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
# A request that stalls is given up after 30 s and retried, where npm waits five minutes by
# default: longer than tests/images.py lets a build stay silent, so a stalled download stopped
# the build instead of being retried (#360).
RUN npm ci --no-audit --no-fund --fetch-timeout=30000 --fetch-retries=5
COPY web ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src ./src
COPY contracts ./contracts
COPY migrations ./migrations
COPY examples ./examples
# The gallery a person chooses a first process from (ADR-0136 §1).
COPY blueprints/gallery ./blueprints/gallery
# The probe the load measurement runs (S-04, `taktusctl load measure`, ADR-0223).
COPY blueprints/self-operation/processes/S-04-load-probe.yaml ./blueprints/self-operation/processes/
# The method scaffolds the catalogue ships, registered with `taktusctl skill register` (ADR-0307).
COPY scaffolds ./scaffolds
RUN uv sync --frozen --no-dev

FROM python:3.13-slim-bookworm AS runtime
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 TAKTUS_STATE_DIR=/var/lib/taktus \
    TAKTUS_GALLERY_DIRECTORY=/app/blueprints/gallery
# The user is pinned by number, 999: the chart runs the image as that number under runAsNonRoot
# (deploy/k8s/chart/values.yaml, securityContext), and it must own what the image owns.
# The distribution's security fixes are applied at build time: they reach the archive days or
# weeks before the base image's tag is rebuilt with them (ADR-0173 §2).
RUN apt-get update && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 999 taktus \
    && useradd --system --uid 999 --gid taktus --home-dir /app taktus \
    && mkdir -p /var/lib/taktus && chown taktus:taktus /var/lib/taktus
WORKDIR /app
COPY --from=build --chown=taktus:taktus /app /app
COPY --from=web --chown=taktus:taktus /web/build /app/web/build
USER taktus
VOLUME ["/var/lib/taktus"]
EXPOSE 8080
CMD ["taktusd"]
