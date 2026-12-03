# AI Agent Isolation Workshop

## Levantar Bronson

Desde la raíz del repositorio, con Docker y Docker Compose instalados, verificá que exista `bronson/.env`. Si ya tenías un `.env` en la raíz, movelo a `bronson/.env`. Para una instalación nueva, crealo a partir del ejemplo:

```sh
cp -n bronson/.env.example bronson/.env
```

Configurá allí tu clave de OpenRouter si vas a usar OpenCode en los workspaces. Después ejecutá:

```sh
docker compose --project-directory bronson config --quiet
docker compose --project-directory bronson up --build -d
```

También podés ejecutar `docker compose up --build -d` desde `bronson/`. El nombre del proyecto Compose sigue siendo `ai-agent-isolation-workshop` para conservar las imágenes y los volúmenes existentes. La red se llama `bronson`; para migrar workspaces dinámicos desde la red anterior, consultá `bronson/README.md`.

Abrí <https://dev.bronson.localhost:8443/>. Caddy usa una CA local para el certificado HTTPS; para evitar advertencias, confiá en el certificado `/data/caddy/pki/authorities/local/root.crt` del contenedor de Caddy. Los usuarios de demostración son `user1` / `password1!` y `user2` / `password2!`.
