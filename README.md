# Aislamiento de Agentes de IA: Estrategias de Confinamiento en la Organización

Repositorio oficial de materiales, diapositivas y laboratorio práctico (**Bronson**) de la charla dictada por **Fabian Martinez Portantier** (Co-Founder & CTO en [Securetia](https://www.securetia.com)).

> **"No apagues el loop autónomo: encerralo."**

---

## Contenido del repositorio

* **`presentacion.md` / Slides (Marp):** Material completo de la charla sobre vectores de riesgo en agentes autónomos, fallas en defensas tradicionales, espectro de aislamiento (`Host` ➔ `OS Primitives` ➔ `Contenedores` ➔ `gVisor` ➔ `microVMs`) y patrones de implementación.
* **`bronson/` (Prueba de Concepto Multi-Tenant):** Stack autocontenido con Docker Compose que demuestra cómo orquestar entornos aislados bajo demanda por usuario autenticado, integrando **Caddy**, un **Spawner en FastAPI**, **code-server**, **OpenCode** y **Hugo**.

> **Importante:** Bronson es una **prueba de concepto (PoC)** educativa para demostrar patrones de arquitectura multi-usuario. No debe exponerse a internet ni utilizarse en producción sin aplicar las mejoras detalladas en la sección de [Seguridad y alcance](#seguridad-y-alcance-de-la-poc).

---

## Cómo visualizar o compilar la presentación

La presentación está escrita en Markdown utilizando [Marp](https://marp.app/).

1. **Desde VS Code / code-server:** Instalá la extensión [Marp for VS Code](https://marketplace.visualstudio.com/items?itemName=marp-team.marp-vscode) y abrí `presentacion.md` para previsualizar o exportar a PDF/HTML.
2. **Desde la línea de comandos (Marp CLI):**

   ```sh
   npx @marp-team/marp-cli@latest presentacion.md --pdf --allow-local-files
   ```

---

## Bronson: Arquitectura de la Prueba de Concepto

Bronson implementa una arquitectura *In-House* multi-usuario donde cada persona autenticada obtiene su propio contenedor y volumen persistente sin exponer puertos internos al host:

```text
[Navegador Usuario]
       │ HTTPS (:8443)
       ▼
┌──────────────────────────────────────────────────────────┐
│  Caddy (Reverse Proxy + caddy-security)                  │
│   ├── auth.bronson.localhost    ──► Portal Login (JWT)   │
│   ├── dev.bronson.localhost     ──► code-server (:8080)  │
│   └── preview.bronson.localhost ──► Hugo Server (:1313)  │
└──────────────┬───────────────────────────┬───────────────┘
               │ /provision*               │ X-Token-Subject
               ▼                           ▼
┌─────────────────────────┐   ┌────────────────────────────┐
│  Spawner (FastAPI)      │   │  bronson-workspace-<user>  │
│  - Lee cookie JWT       │──►│  - code-server + OpenCode  │
│  - Crea contenedor/vol  │   │  - Hugo (--watch)          │
└─────────────────────────┘   └────────────────────────────┘
```

### Componentes principales

* **Caddy (`caddy/`):** Compilado con el plugin `caddy-security`. Termina TLS local, presenta el portal de autenticación, emite cookies JWT e inyecta el header `X-Token-Subject` para enrutar dinámicamente cada solicitud al contenedor del usuario.
* **Spawner (`spawner/`):** API en FastAPI que recibe peticiones en `/provision`, extrae y sanitiza la identidad desde la cookie autenticada y crea o reutiliza el contenedor (`bronson-workspace-<usuario>`) y su volumen Docker (`bronson-workspace-<usuario>`).
* **Workspace (`workspace/`):** Imagen basada en Debian Bookworm que corre **code-server**, **OpenCode** y **Hugo** gestionados por `supervisord` bajo un usuario sin privilegios (`UID/GID 2000`). Si el volumen está vacío, siembra automáticamente un sitio Hugo de ejemplo (`workspace/sample-site/`).
* **Orquestación (`docker-compose.yml`):** Construye las imágenes, crea la red interna `bronson` y levanta Caddy y el Spawner.

---

## Puesta en marcha rápida (Bronson)

### Requisitos previos

* Docker y Docker Compose v2+.
* Conexión a internet para descargar imágenes base y dependencias durante el primer build.
* Puertos locales `8080` y `8443` disponibles.
* *(Opcional)* Una API Key de [OpenRouter](https://openrouter.ai/) para utilizar modelos en OpenCode.

### Pasos de instalación

1. **Configurar variables de entorno** (ejecutar dentro de la carpeta del proyecto):
```sh
cp -n .env.example .env

```


Editá `.env` según necesites:
| Variable | Descripción | Valor por defecto |
| --- | --- | --- |
| `PROJECT` | Prefijo para contenedores, red y subdominios | `bronson` |
| `DOMAIN` | Dominio base utilizado por Caddy | `localhost` |
| `OPENROUTER_API_KEY` | Clave inyectada en los workspaces para OpenCode | *(vacío)* |


2. **Construir y levantar el stack:**
```sh
docker compose config --quiet
docker compose --profile build-only build workspace-image
docker compose up --build -d
```


3. **Acceder al portal de autenticación:**
Abrí **[https://auth.bronson.localhost:8443/](https://www.google.com/search?q=https://auth.bronson.localhost:8443/)** e iniciá sesión con alguno de los usuarios de demostración configurados en `caddy/Caddyfile`:
| Usuario | Contraseña de demostración |
| --- | --- |
| `user1` | `password1!` |
| `user2` | `password2!` |


*(Nota: El portal solicita credenciales de usuario y luego la contraseña del sandbox).*
4. **Abrir tu entorno:**
Desde el portal hacé clic en **VS Code (Agente)** o **Vista Previa Hugo**. Caddy enviará la solicitud a `/provision`, el Spawner creará tu contenedor bajo demanda y te redirigirá automáticamente:
* **Portal de login:** `https://auth.bronson.localhost:8443/`
* **Editor web + OpenCode:** `https://dev.bronson.localhost:8443/`
* **Vista previa en vivo (Hugo):** `https://preview.bronson.localhost:8443/`



### Confiar en el certificado TLS local (Opcional)

Caddy genera una Autoridad Certificadora (CA) interna. Para evitar advertencias en el navegador, podés extraer el certificado raíz e importarlo en tu sistema:

```sh
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./caddy-root.crt

```

---

## Operación, diagnóstico y limpieza

* **Ver estado y logs del stack:**
```sh
docker compose ps
docker compose logs -f caddy spawner
```


* **Inspeccionar un workspace dinámico:**
```sh
docker logs -f bronson-workspace-user1
docker exec bronson-workspace-user1 supervisorctl -c /etc/supervisor/conf.d/supervisord.conf status
```


* **Detener el entorno:**
```sh
docker compose down
```


> **Nota sobre contenedores dinámicos:** Los contenedores `bronson-workspace-<usuario>` son creados directamente por el Spawner a través de la API de Docker, por lo que `docker compose down` no los elimina automáticamente. Para limpiarlos junto con sus volúmenes:
> ```sh
> docker rm -f $(docker ps -aq --filter "label=managed-by=workspace-spawner")
> docker volume rm $(docker volume ls -q --filter "label=project=bronson")
> ```


---

## Seguridad y alcance de la PoC

Tal como se analiza en la charla (*Nivel 2 vs. Niveles 3 y 4 del Espectro de Aislamiento*), esta prueba de concepto incluye controles básicos (`user 2000:2000`, `cap_drop: ALL`, `no-new-privileges: true`, límites de memoria/CPU y red interna sin puertos expuestos), pero presenta compromisos deliberados para facilitar su ejecución local:

* **Kernel compartido (`runc`):** Los contenedores corren con el runtime estándar de Docker. En producción con código no confiable se recomienda habilitar **gVisor** (`runtime="runsc"`, ya preparado como comentario en `spawner/main.py`) o **microVMs** (`Firecracker` / `Kata`).
* **Acceso al Docker Socket:** El servicio `spawner` monta `/var/run/docker.sock` y comparte la red bridge con los workspaces. En un entorno productivo el plano de control debe estar estrictamente segmentado.
* **Autenticación y secretos de demostración:** Las contraseñas incluidas en el `Caddyfile` son públicas y la `OPENROUTER_API_KEY` se comparte entre workspaces. En producción debe utilizarse SSO federado (**OIDC**) y un *Credential Proxy* que evite exponer tokens dentro del entorno del agente.
* **Sin recolección de basura automática:** Los contenedores dinámicos permanecen activos tras crearse; en producción se requiere un *garbage collector* por inactividad.

---

## Licencia y contacto

Material desarrollado por **[Securetia](https://www.securetia.com)**. Para consultas sobre arquitectura segura de agentes de IA, auditorías o talleres corporativos, visitá [www.securetia.com](https://www.securetia.com).