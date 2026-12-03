# Etapa 1: Compilar Caddy con el plugin caddy-security usando xcaddy
FROM caddy:2-builder AS builder

RUN xcaddy build \
    --with github.com/greenpau/caddy-security

# Etapa 2: Imagen final limpia basada en la oficial de Caddy
FROM caddy:2

COPY --from=builder /usr/bin/caddy /usr/bin/caddy