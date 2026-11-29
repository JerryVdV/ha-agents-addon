ARG BUILD_FROM

# Build a current ttyd web client: the one embedded in the ttyd 1.7.7 binary
# predates OSC 52 clipboard support, so startup serves this build via --index.
# Built with yarn so ttyd's lockfile is honored (npm resolves newer transitive
# deps and fails type-checking). Everything is pinned - ttyd commit, corepack,
# lockfile deps - so the output is reproducible. COREPACK_INTEGRITY_KEYS=0
# keeps the pinned corepack working across npm signing-key rotations;
# integrity comes from the yarn.lock checksums. Drop this stage and the
# --index flag once a ttyd release newer than 1.7.7 ships.
#
# KNOWN FLAKE, CI ONLY: under QEMU aarch64 emulation this stage has died with
# SIGILL (exit 132) on one run and passed on the next with identical input -
# Node's JIT and QEMU's TCG do not get along. It does not affect users: the
# Supervisor builds the add-on natively on their own hardware, with no
# emulation. Re-run the CI job when it happens.
#
# Do NOT "fix" this with FROM --platform=$BUILDPLATFORM. That variable only
# exists under BuildKit; the Supervisor's classic builder leaves it empty and
# the build dies on this very line with "failed to parse platform". Verified
# 2026-11-01.
FROM ${BUILD_FROM} AS ttyd-client
RUN apk add --no-cache curl nodejs npm
ARG TTYD_CLIENT_COMMIT=2922cb89f518bae4d0fcf4d757a7419638fc71fc
RUN curl -fsSL --retry 5 --retry-delay 2 --retry-all-errors \
        "https://github.com/tsl0922/ttyd/archive/${TTYD_CLIENT_COMMIT}.tar.gz" \
        | tar xz && mv "ttyd-${TTYD_CLIENT_COMMIT}" /ttyd
WORKDIR /ttyd/html
ENV COREPACK_ENABLE_DOWNLOAD_PROMPT=0 \
    COREPACK_NPM_REGISTRY=https://registry.npmjs.org \
    COREPACK_INTEGRITY_KEYS=0
RUN npm install -g corepack@0.35.0 && corepack enable && \
    yarn install --immutable && yarn run inline

FROM ${BUILD_FROM}

# Labels
LABEL maintainer="JerryVdV (fork of Robson Felix's claudecode)"
LABEL org.opencontainers.image.title="HA Agents for Home Assistant"
LABEL org.opencontainers.image.description="Claude Code and Gemini CLI with web terminal and HA integration"
LABEL org.opencontainers.image.source="https://github.com/JerryVdV/ha-agents-addon"
LABEL org.opencontainers.image.licenses="MIT"

# Environment setup
ENV \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    TERM=xterm-256color

# Install system dependencies (ttyd installed separately as static binary)
RUN apk add --no-cache \
    bash \
    curl \
    git \
    github-cli \
    jq \
    nodejs \
    npm \
    openssh-client \
    libstdc++ \
    ncurses \
    vim \
    nano \
    tmux \
    coreutils \
    findutils \
    grep \
    sed \
    gawk \
    ca-certificates \
    openssl \
    ripgrep \
    p7zip \
    poppler-utils \
    socat \
    && update-ca-certificates

# Install ttyd static binary (avoids libwebsockets issues); the web client
# it serves comes from the ttyd-client build stage above (see --index).
ARG BUILD_ARCH
# Checksums from the release's SHA256SUMS (1.7.7); only amd64 and aarch64 are built.
RUN case "${BUILD_ARCH}" in \
        amd64) TTYD_ARCH="x86_64"; TTYD_SHA=8a217c968aba172e0dbf3f34447218dc015bc4d5e59bf51db2f2cd12b7be4f55 ;; \
        aarch64) TTYD_ARCH="aarch64"; TTYD_SHA=b38acadd89d1d396a0f5649aa52c539edbad07f4bc7348b27b4f4b7219dd4165 ;; \
        *) echo "unsupported arch ${BUILD_ARCH}"; exit 1 ;; \
    esac && \
    curl -fsSL --retry 5 --retry-delay 2 --retry-all-errors \
        "https://github.com/tsl0922/ttyd/releases/download/1.7.7/ttyd.${TTYD_ARCH}" -o /usr/bin/ttyd && \
    echo "${TTYD_SHA}  /usr/bin/ttyd" | sha256sum -c - && \
    chmod +x /usr/bin/ttyd
COPY --from=ttyd-client /ttyd/html/dist/inline.html /usr/share/ttyd/index.html
# "⌨ Invoeren": a text field above the terminal for pasting on phones (the browser
# terminal has no paste menu there). Inserted just before </body>; the build fails if the
# marker is missing, so a changed ttyd client cannot silently drop it.
COPY rootfs/usr/share/ttyd/input-bar.html /usr/share/ttyd/input-bar.html
RUN python3 -c "import pathlib; p=pathlib.Path('/usr/share/ttyd/index.html'); s=p.read_text(); \
    bar=pathlib.Path('/usr/share/ttyd/input-bar.html').read_text(); \
    assert s.count('</body>')==1, 'no </body> in ttyd index.html'; \
    p.write_text(s.replace('</body>', bar+'</body>'))" \
    && grep -q 'hag-btn' /usr/share/ttyd/index.html

# Install hass-mcp for Home Assistant integration and pymodbus for Modbus operations
# Pinned; bump deliberately (hass-mcp is what the agents talk to HA through).
RUN pip3 install --no-cache-dir --break-system-packages \
    hass-mcp==0.6.1 pymodbus==3.16.2 pyserial==3.5

# Install mbpoll (Modbus command line tool) from source
RUN apk add --no-cache --virtual .build-deps \
    build-base \
    cmake \
    libmodbus-dev \
    && git clone --depth 1 --branch v1.5.4 https://github.com/epsilonrt/mbpoll.git /tmp/mbpoll \
    && cd /tmp/mbpoll \
    && test "$(git rev-parse HEAD)" = d541211d0e2451888de11c82fb1604c3d6285b1a \
    && mkdir build && cd build \
    && cmake .. \
    && make \
    && make install \
    && cd / \
    && rm -rf /tmp/mbpoll \
    && apk del .build-deps \
    && apk add --no-cache libmodbus

# Install @playwright/mcp into /opt to avoid colliding with hass-mcp's
# /usr/local/bin/mcp (both packages would otherwise install a binary named
# `mcp` at the same path). Then symlink the actual playwright-mcp binary
# (different name, no collision) into /usr/local/bin so it lives in PATH and
# in a conventional location — Claude Code's `auto` permission classifier
# treats /opt as unusual.
RUN npm install -g --prefix=/opt/playwright-mcp @playwright/mcp && \
    ln -s /opt/playwright-mcp/bin/playwright-mcp /usr/local/bin/playwright-mcp && \
    npm cache clean --force && \
    rm -rf /root/.npm /tmp/*

# Install Home Assistant CLI (ha command)
# Pinned and retried: a transient DNS failure used to abort the whole build
# (curl exit 6). Upstream publishes only amd64 and aarch64, so other arches skip
# the CLI with a warning instead of failing the build on a 404.
# Checksums of the 5.2.0 release assets; update them together with the version.
ARG HA_CLI_VERSION=5.2.0
RUN case "${BUILD_ARCH}" in \
        amd64) HA_SHA=701be67aee9f1e092254097a40d006b450d1578641a262258b182237987e7479 ;; \
        aarch64) HA_SHA=af8c03ccddb65d223d7b7dab1570197b8a2ff8fc7139c1db054d08a91a4f8073 ;; \
        *) echo "unsupported arch ${BUILD_ARCH}"; exit 1 ;; \
    esac && \
    curl -fsSL --retry 5 --retry-delay 2 --retry-all-errors \
        "https://github.com/home-assistant/cli/releases/download/${HA_CLI_VERSION}/ha_${BUILD_ARCH}" \
        -o /usr/local/bin/ha && \
    echo "${HA_SHA}  /usr/local/bin/ha" | sha256sum -c - && \
    chmod +x /usr/local/bin/ha

# Install Gemini CLI. Pinned (bump GEMINI_CLI_VERSION deliberately); runtime updates
# go to /data/npm-cli (addon-start), like Claude Code's. Smoke-tested here so a broken
# release fails the build instead of shipping.
ARG GEMINI_CLI_VERSION=0.71.1
RUN npm install -g --no-fund --no-audit "@google/gemini-cli@${GEMINI_CLI_VERSION}" \
    && timeout 60 gemini --version < /dev/null \
    && echo "${GEMINI_CLI_VERSION}" > /etc/gemini-code-version \
    && npm cache clean --force \
    && rm -rf /root/.npm /tmp/*

# Install Claude Code. Deliberately the LAST install layer: it changes on every
# release (BUILD_VERSION is in its cache key), so everything before it stays cached
# and users only re-download this layer and the small COPY layers after it.
# 2.1.113 replaced the JS entrypoint with a Bun-compiled native binary, whose
# JavaScriptCore requires AVX. Hosts that lack it - notably VMs exposing the
# generic kvm64 CPU model - cannot run 2.1.113+ (it deadlocks or dies with
# SIGILL). Fix that at the hypervisor (Proxmox CPU type "host"), not here.
# No version is hardcoded: take latest when it runs, otherwise the newest
# release that passes a smoke test, so the add-on still builds on such hosts.
# Since config.yaml declares `image:`, users pull this image rather than building
# it, so this smoke test runs on CI hardware - which always has AVX and therefore
# cannot speak for the user's CPU. The startup script re-runs this same script
# when the baked CLI turns out not to run on the host it landed on.
# The package pulls a ~240MB platform-native binary via optional deps, so clean
# the npm cache and temp dirs in the SAME layer - otherwise ~100MB+ of cache
# gets baked into the image.
COPY install-claude.sh /usr/local/bin/install-claude.sh
# BUILD_VERSION (passed by the Supervisor, and by the builder in CI) is
# referenced inside the RUN so its value is part of this layer's cache key.
# Without it nothing in this layer changes on a version-only bump -- and with
# .dockerignore the build context does not change either -- so the layer cache
# serves the PREVIOUS build's Claude Code and a new release ships a stale CLI.
# Reported by @epicfailing in #54. It matters more now that config.yaml declares
# `image:`: the resolving build happens once in CI, so one stale layer would go
# out to everyone instead of to a single host.
ARG BUILD_VERSION
RUN chmod +x /usr/local/bin/install-claude.sh \
    && echo "addon $BUILD_VERSION" > /etc/claude-code-built-for \
    && /usr/local/bin/install-claude.sh \
    && npm cache clean --force \
    && rm -rf /root/.npm /tmp/*

# Create necessary directories (NOT /root/.claude - will be symlinked at runtime)
RUN mkdir -p \
    /homeassistant \
    /root/.config \
    /root/.local/bin

# Add-on-managed CLAUDE.md (copied to the persistent dir at runtime)
COPY CLAUDE.addon.md /usr/share/claudecode/CLAUDE.addon.md
# Shared house rules for all agents (copied to /data/agents/AGENTS.md at runtime).
COPY AGENTS.addon.md /usr/share/ha-agents/AGENTS.addon.md

# Shell and tmux config.
# These were heredocs (RUN cat > file << 'EOF'), which require BuildKit and a
# `# syntax=docker/dockerfile:1.4` directive. Builders without heredoc support
# parsed the body as Dockerfile instructions ("unknown instruction: set").
# COPY works on every builder and needs no syntax image.
COPY rootfs/root/.tmux.conf /root/.tmux.conf
COPY rootfs/root/.bashrc /root/.bashrc
COPY rootfs/usr/local/bin/claude-auto-launch rootfs/usr/local/bin/agent-launch rootfs/usr/local/bin/agent-menu /usr/local/bin/
RUN chmod +x /usr/local/bin/claude-auto-launch /usr/local/bin/agent-launch /usr/local/bin/agent-menu

# Playwright MCP launcher: resolves the Playwright Browser hostname each time
# the MCP server starts (see the script for why this can't happen at boot).
COPY rootfs/usr/local/bin/playwright-mcp-launch /usr/local/bin/playwright-mcp-launch
RUN chmod +x /usr/local/bin/playwright-mcp-launch

# Helper to pull the OAuth login URL out of the tmux session and save it to a
# file, working around ttyd/xterm.js not supporting OSC 52 clipboard writes
# and its link detector only scanning one wrapped row at a time.
COPY rootfs/usr/local/bin/claude-login-url /usr/local/bin/claude-login-url
RUN chmod +x /usr/local/bin/claude-login-url

# ha-ws: sends commands to Home Assistant's WebSocket API through the Supervisor
# proxy (registry updates, lovelace/config/save, ... that the REST API lacks and
# that must not be done by editing .storage/ while HA runs). Stdlib only.
COPY stdin-runner.sh /usr/local/bin/stdin-runner.sh
RUN chmod +x /usr/local/bin/stdin-runner.sh

COPY rootfs/usr/local/bin/ha-ws /usr/local/bin/ha-ws
RUN chmod +x /usr/local/bin/ha-ws

# Ensure .bashrc is sourced for login shells too
RUN echo 'source ~/.bashrc' > /root/.profile

# Set up PATH. Runtime CLI updates (/data/npm-cli, first) and extra_npm_packages
# (/data/npm-extra, last) are added by addon-start; both live in /data, which only
# this add-on can write.
ENV PATH="/root/.local/bin:${PATH}"

# Set working directory
WORKDIR /homeassistant

# Startup script (persistence in /data, Claude settings and MCP, background updates,
# terminal via ingress only). See rootfs/usr/local/bin/addon-start.
COPY rootfs/usr/local/bin/addon-start rootfs/usr/local/bin/agents-sync-rules rootfs/usr/local/bin/login-link-watcher rootfs/usr/local/bin/login-link rootfs/usr/local/bin/agy-install rootfs/usr/local/bin/terminal-input /usr/local/bin/
RUN chmod +x /usr/local/bin/addon-start /usr/local/bin/agents-sync-rules /usr/local/bin/login-link-watcher /usr/local/bin/login-link /usr/local/bin/agy-install /usr/local/bin/terminal-input

# Health check. The terminal listens on a unix socket (only the ingress proxy reaches it
# over TCP), so probe the socket. Updates no longer run before the terminal starts, so
# the start period no longer has to cover a 240 MB download.
HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=3 \
    CMD curl -sf --unix-socket /tmp/ha-agents/ttyd.sock http://localhost/ > /dev/null || exit 1

ENTRYPOINT []
CMD ["/usr/local/bin/addon-start"]
