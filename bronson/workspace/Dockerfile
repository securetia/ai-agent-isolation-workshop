FROM debian:bookworm-slim

# Evitar prompts interactivos durante apt
ENV DEBIAN_FRONTEND=noninteractive

ARG USER_UID=2000
ARG USER_GID=2000
# BuildKit lo define automáticamente (amd64 / arm64).
ARG TARGETARCH

# 1. Instalar utilidades básicas, Git, curl, supervisor y ripgrep (lo usa OpenCode)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    git \
    supervisor \
    build-essential \
    gnupg \
    procps \
    ripgrep \
    && rm -rf /var/lib/apt/lists/*

# 2. Instalar Hugo Extended (paquete acorde a la arquitectura del build)
ARG HUGO_VERSION=0.169.0
RUN set -eux; \
    case "${TARGETARCH:-amd64}" in \
        amd64) hugo_arch="amd64" ;; \
        arm64) hugo_arch="arm64" ;; \
        *) echo "TARGETARCH no soportado: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    curl -fsSL -o /tmp/hugo.deb \
        "https://github.com/gohugoio/hugo/releases/download/v${HUGO_VERSION}/hugo_extended_withdeploy_${HUGO_VERSION}_linux-${hugo_arch}.deb"; \
    dpkg -i /tmp/hugo.deb; \
    rm -f /tmp/hugo.deb

# 3. Instalar OpenCode desde el instalador oficial, con versión fija.
ARG OPENCODE_VERSION=2.4.3

# 4. Instalar code-server fijando versión mediante paquete .deb
ARG CODE_SERVER_VERSION=4.144.0
RUN set -eux; \
    case "${TARGETARCH:-amd64}" in \
        amd64) cs_arch="amd64" ;; \
        arm64) cs_arch="arm64" ;; \
        *) echo "TARGETARCH no soportado: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    curl -fsSL -o /tmp/code-server.deb \
        "https://github.com/coder/code-server/releases/download/v${CODE_SERVER_VERSION}/code-server_${CODE_SERVER_VERSION}_${cs_arch}.deb"; \
    dpkg -i /tmp/code-server.deb; \
    rm -f /tmp/code-server.deb

# 5. Crear el usuario 'user' con UID/GID 2000.
# Debe coincidir con el `user:` de docker-compose.yml y con `user=user` de supervisord.
RUN groupadd -g $USER_GID user && \
    useradd -u $USER_UID -g user -m -s /bin/bash user && \
    mkdir -p /home/user/workspace && \
    chown -R user:user /home/user

# 6. Copiar configuración de supervisor y sitio Hugo de ejemplo
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf
COPY sample-site /opt/workspace-sample
COPY entrypoint.sh /usr/local/bin/workspace-entrypoint.sh
RUN chmod +x /usr/local/bin/workspace-entrypoint.sh

# Valores por defecto para ejecutar la imagen sin compose/spawner.
# En el stack real se sobrescriben desde .env.
ENV PROJECT=bronson
ENV DOMAIN=localhost
ENV PATH="/home/user/.opencode/bin:${PATH}"

USER user
RUN curl -fsSL https://opencode.ai/v2/install | bash -s -- --version ${OPENCODE_VERSION}

# Puertos: 8080 (code-server) y 1313 (Hugo)
# EXPOSE 8080 1313

WORKDIR /home/user

CMD ["/usr/local/bin/workspace-entrypoint.sh"]
