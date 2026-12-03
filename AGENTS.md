# AGENTS.md

Docker Compose workshop: Caddy SSO in front of per-user code-server/Hugo workspaces; a FastAPI spawner creates workspace containers on demand.

## Stack map

All Compose files and build contexts live in `bronson/`. Run the Compose commands below from `bronson/`, or from the repository root use `docker compose --project-directory bronson ...`. Copy `bronson/.env.example` to `bronson/.env` if it does not exist. The Compose project retains its original name so existing named volumes remain available. The Docker network is named `bronson`; migrate existing dynamic workspaces from the previous network as described in `bronson/README.md`.

- `bronson/docker-compose.yml` — Compose project `ai-agent-isolation-workshop` (pinned via `name:`), network `bronson`. `caddy` publishes 8080/8443 (HTTP and HTTPS on unprivileged ports); `spawner` mounts the Docker socket; `workspace` is a pre-provisioned `workspace-user1` demo using `vol_workspace_user1`.
- `bronson/caddy/Caddyfile` — custom Caddy built with `xcaddy` + `greenpau/caddy-security`. Hosts are `auth|dev|preview.${PROJECT}.${DOMAIN}`; `localhost` redirects to `dev`. Local users `user1`/`user2`; identity DB `/data/caddy/users.json`. Proxies `workspace-{X-Token-Subject}:8080|1313` and routes `/provision*` to `spawner:5000`.
- `bronson/spawner/main.py` — FastAPI on `:5000` (`/healthz`, `/provision`). Derives the user from the `AUTHP_ACCESS_TOKEN` JWT cookie, creates `workspace-<user>` + `vol_workspace_<user>` from `WORKSPACE_IMAGE` on `NETWORK_NAME`.
- `bronson/workspace/` — Debian bookworm image, supervisord as UID/GID 2000 `user`; `entrypoint.sh` seeds `/opt/workspace-sample` into an empty/non-Hugo volume, then starts supervisord; code-server `:8080` (`--auth none`), Hugo `:1313`, OpenCode CLI under `/home/user/.opencode/bin`. Supervisor control socket is `/home/user/supervisor.sock`.
- `opencode.jsonc` — repo-local OpenCode config (OpenRouter only, `openrouter/auto-code`). It is not copied into workspace containers.

## Commands

- Validate Compose interpolation: `docker compose config`
- Build/start: `docker compose up --build -d` (first build compiles Caddy and downloads Hugo/code-server/OpenCode; several minutes)
- Build the presentation PDF (from the repository root): `./presentacion/build-pdf.sh` (uses `marpteam/marp-cli`; output `presentacion/presentacion.pdf`)
- Status/logs: `docker compose ps`, `docker compose logs -f caddy spawner workspace`
- Inspect Caddy's effective route order without provisioning: `docker compose exec caddy caddy adapt --config /etc/caddy/Caddyfile --adapter caddyfile --pretty` (do not run `caddy validate` against the live `/data` DB)
- Workspace services: `docker compose exec workspace supervisorctl -c /etc/supervisor/conf.d/supervisord.conf status`
- Health: `docker compose exec spawner python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:5000/healthz').status)"`; `docker compose exec workspace curl -fsS http://127.0.0.1:8080/healthz`
- Auth routing: `curl -kI https://dev.bronson.localhost:8443/` → 302 to auth; `https://auth.bronson.localhost:8443/` → 302 to `/login`; `curl -sI http://localhost:8080/` → 301 to `https://localhost:8443/`.
- Full login (two-step: credentials → sandbox password) and provision:
  ```sh
  jar=/tmp/cookies.txt; base=https://auth.bronson.localhost:8443
  curl -k -sS -c "$jar" -H "Origin: $base" -d 'username=user1&password=password1!&realm=local' -D /tmp/h -o /dev/null "$base/login"
  loc=$(grep -i '^location:' /tmp/h | tr -d '\r' | sed 's/^[Ll]ocation: //'); sid=${loc##*/}
  curl -k -sS -b "$jar" -c "$jar" -o /dev/null "$loc"
  curl -k -sS -b "$jar" -c "$jar" -H "Origin: $base" -d "secret=password1!&sandbox_id=$sid&submit=" -o /dev/null "$base/sandbox/$sid/password-auth"
  curl -k -sS -b "$jar" -c "$jar" -o /dev/null "$loc"
  curl -k -sS -b "$jar" -o /dev/null -w '%{http_code}\n' --max-time 30 https://dev.bronson.localhost:8443/provision
  ```
- Remove dynamic test workspaces before `down`:
  ```sh
  docker ps -a --filter 'name=workspace-' --format '{{.Names}}' | xargs -r docker rm -f
  docker compose down
  docker volume ls -q --filter name=vol_workspace_ | xargs -r docker volume rm
  ```

## Must-know gotchas

- **Auth ordering**: keep `authorize` *inside* the same `route {}` before `reverse_proxy`. At site level, Caddy sorts the `route` group earlier and the proxy runs before authorization (this was a real bypass). Verify with `caddy adapt`.
- **Hostnames/port**: `PROJECT=bronson` + `DOMAIN=localhost` → `auth/dev/preview.bronson.localhost` on HTTPS `:8443` (HTTP `:8080`); `bronson/workspace/supervisord.conf` uses `%(ENV_PROJECT)s.%(ENV_DOMAIN)s` and Hugo's baseURL/liveReloadPort follow the same port. Keep `.env`, Caddyfile and supervisord aligned. `*.localhost` resolves to loopback.
- **HTTP redirects**: `http_port 8080`, `https_port 8443`, and `auto_https disable_redirects` are set because Caddy's automatic HTTP→HTTPS redirect targets 443. The explicit `http://...` site block redirects to `:8443`; add any new host there too.
- **Image/network names**: top-level `name:` pins the Compose project, so the built image is `ai-agent-isolation-workshop-workspace:latest`, which must match `WORKSPACE_IMAGE`. `NETWORK_NAME` must match the Compose network or Caddy cannot resolve `workspace-<user>`.
- **Provisioning is HTTP-only through Caddy**: `/provision*` is routed to `spawner:5000` after `authorize`; the portal links point there. The spawner uses the authenticated cookie only (no `?user=` override) and validates `redirect_url`. Do not publish port 5000; the spawner has the Docker socket.
- **Static `workspace-user1`**: Compose's `workspace` container is the pre-provisioned demo for `user1` and owns `vol_workspace_user1`; the spawner reuses it. Other users get `workspace-<user>` and `vol_workspace_<user>` at runtime.
- **Supervisor config**: `bronson/workspace/supervisord.conf` is the main config and includes the control socket sections; use `supervisorctl -c /etc/supervisor/conf.d/supervisord.conf`. Don't switch to `/etc/supervisor/supervisord.conf` unless you also fix log/pid permissions.
- **Hugo**: `entrypoint.sh` seeds `/opt/workspace-sample` (title/content/layout) when the volume is empty or has no `hugo.toml`/`config.toml`/`content`. Edit `content/_index.md` and `layouts/index.html` to customize the preview; if the volume already has a Hugo site, the entrypoint leaves it alone.
- **OpenRouter key in this sandbox**: the shell exports `OPENROUTER_API_KEY=proxy-managed`, overriding `.env`; the workspace has no proxy CA, so the sentinel returns 401. Recreate with `env -u OPENROUTER_API_KEY docker compose up -d --force-recreate` to use the real `.env` key. Verify from the workspace with `curl -H "Authorization: Bearer $OPENROUTER_API_KEY" https://openrouter.ai/api/v1/key` (expect 200).
- **Volumes**: `vol_workspace_*` are created by the spawner, not Compose; `docker compose down` can fail while dynamic `workspace-*` containers are attached to the network. Remove them first.
- **TLS/demo auth**: Caddy uses `local_certs` + `tls internal`; trust `/data/caddy/pki/authorities/local/root.crt` in the browser. Login is two-step (credentials, then sandbox password). `user1`/`password1!` and `user2`/`password2!` are demo credentials; replace for non-local use.
- **Isolation limits**: code-server is `--auth none` (Caddy is the only gate), and the spawner (Docker socket, host-root equivalent) shares the flat bridge network with workspaces. `runtime: runsc` is commented out. This is a workshop demo, not strict multi-tenant isolation: do not publish the workspace container's internal 8080 or the spawner's 5000. Caddy's host 8080 is only the HTTP→HTTPS redirect.
- **Secrets**: `.env` is gitignored and contains real keys; rotate if exposed. `GOOGLE_CLIENT_ID/SECRET` and `LOCAL_CERTS` are currently unused. `bronson/workspace/` is the image build context and is no longer gitignored.
- **Build reproducibility**: `bronson/workspace/Dockerfile` uses `TARGETARCH` (BuildKit) and pins Hugo/code-server/OpenCode (`2.4.3`); `bronson/spawner/requirements.txt` is still unpinned (`>=`).
