import base64
import json
import os
import re
import socket
import time
from urllib.parse import urlsplit

import docker
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

app = FastAPI(title="Workspace Spawner")
client = docker.from_env()

DOMAIN = os.getenv("DOMAIN", "localhost")
PROJECT = os.getenv("PROJECT", "bronson")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
WORKSPACE_IMAGE = os.getenv(
    "WORKSPACE_IMAGE", "bronson-workspace:latest"
)
NETWORK_NAME = os.getenv("NETWORK_NAME", "bronson")


def get_user_from_jwt(token: str) -> str:
    """Decodifica el payload JWT de Caddy sin librerías externas."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return ""
        # Ajuste de relleno base64
        payload_b64 = parts[1] + "=" * (-len(parts[1]) % 4)
        payload_json = base64.urlsafe_b64decode(payload_b64).decode("utf-8")
        data = json.loads(payload_json)

        # authp suele guardar la identidad en 'sub', 'email', 'username' o 'id'
        user_identity = (
            data.get("sub")
            or data.get("email")
            or data.get("username")
            or data.get("id")
            or ""
        )

        # En caso de que venga anidado en claims estándar
        if not user_identity and "user" in data:
            user_data = data["user"]
            if isinstance(user_data, dict):
                user_identity = (
                    user_data.get("username")
                    or user_data.get("email")
                    or user_data.get("id")
                    or ""
                )

        return user_identity
    except Exception:
        return ""


def sanitize_username(raw_user: str) -> str:
    clean = raw_user.split("@")[0].lower()
    # Docker DNS names should not contain underscores; keep only [a-z0-9-].
    clean = re.sub(r"[^a-z0-9-]", "", clean)
    if not clean:
        raise HTTPException(
            status_code=400, detail="Identificador de usuario inválido"
        )
    return clean


def safe_redirect_url(value: str) -> str:
    """Only allow local absolute paths to avoid open redirects."""
    if not value or not value.startswith("/") or value.startswith("//"):
        return "/"
    if "\\" in value or "\r" in value or "\n" in value:
        return "/"
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc:
        return "/"
    return value


def wait_for_port(host: str, port: int, timeout: float = 12.0) -> bool:
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except (socket.timeout, ConnectionRefusedError, OSError):
            time.sleep(0.3)
    return False


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.get("/provision", response_class=HTMLResponse)
async def provision_workspace(
    request: Request,
    redirect_url: str = Query("/", description="Ruta final de retorno"),
):
    redirect_url = safe_redirect_url(redirect_url)
    # The identity comes from the Caddy-issued cookie. Do not accept a
    # caller-supplied username: that would allow cross-tenant impersonation.
    raw_user = None

    # 1. Buscar en las cookies conocidas de Caddy authp
    if not raw_user:
        target_cookies = [
            "AUTHP_ACCESS_TOKEN",
            "access_token",
            "authp_access_token",
        ]
        for cookie_name in target_cookies:
            token = request.cookies.get(cookie_name)
            if token:
                raw_user = get_user_from_jwt(token)
                if raw_user:
                    break

    # 2. Búsqueda insensible a mayúsculas si no se encontró en el paso previo
    if not raw_user:
        for name, value in request.cookies.items():
            if "access_token" in name.lower():
                raw_user = get_user_from_jwt(value)
                if raw_user:
                    break

    if not raw_user:
        raise HTTPException(
            status_code=400,
            detail="No se pudo extraer la identidad del usuario desde AUTHP_ACCESS_TOKEN",
        )

    username = sanitize_username(raw_user)
    container_name = f"{PROJECT}-workspace-{username}"
    volume_name = f"{PROJECT}-workspace-{username}"

    # 3. Ciclo de Docker: Verificar o Crear
    container = None
    try:
        container = client.containers.get(container_name)
    except docker.errors.NotFound:
        pass

    # Si existe pero no está corriendo, o está en estado muerto/stale de gVisor, eliminarlo
    if container is not None and container.status != "running":
        try:
            container.remove(force=True)
        except Exception:
            pass
        container = None

    # Si no existe (o acabamos de borrar el caído), lo creamos desde cero
    if container is None:
        try:
            client.volumes.get(volume_name)
        except docker.errors.NotFound:
            client.volumes.create(
                name=volume_name,
                labels={"owner": username, "project": PROJECT},
            )

        container = client.containers.run(
            image=WORKSPACE_IMAGE,
            name=container_name,
            #runtime="runsc",
            user="2000:2000",
            network=NETWORK_NAME,
            volumes={
                volume_name: {"bind": "/home/user/workspace", "mode": "rw"},
                #"/opt/bronson/supervisord.conf": {
                #    "bind": "/etc/supervisor/conf.d/supervisord.conf",
                #    "mode": "ro",
                #},
            },
            environment={
                "USER_ID": username,
                "DOMAIN": DOMAIN,
                "PROJECT": PROJECT,
                "OPENROUTER_API_KEY": OPENROUTER_API_KEY,
            },
            labels={
                "owner": username,
                "project": PROJECT,
                "managed-by": "workspace-spawner",
            },
            security_opt=["no-new-privileges:true"],
            cap_drop=["ALL"],
            cap_add=["CHOWN", "SETUID", "SETGID"],
            mem_limit="1500m",
            nano_cpus=2000000000,
            detach=True,
        )

    # 4. Esperar a que el puerto interno responda
    ready = wait_for_port(container_name, 8080, timeout=12.0)

    if not ready:
        return HTMLResponse(
            content=f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta http-equiv="refresh" content="3">
            <title>Inicializando Espacio</title>
            <style>
                body {{ font-family: monospace; background: #0f172a; color: #f8fafc; display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }}
                .box {{ text-align: center; border: 1px solid #334155; padding: 2rem; border-radius: 8px; background: #1e293b; }}
            </style>
        </head>
        <body>
            <div class="box">
                <h2>Iniciando espacio de trabajo seguro...</h2>
                <p>Configurando contenedor aislado para <strong>{username}</strong>.</p>
                <p>Reintentando conexión automáticamente...</p>
            </div>
        </body>
        </html>
        """,
            status_code=202,
        )

    return RedirectResponse(url=redirect_url, status_code=303)
