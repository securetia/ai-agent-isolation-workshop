# Bronson

Bronson es un stack de Docker Compose para un taller de aislamiento de agentes de IA. Ofrece un editor web con OpenCode y una vista previa de Hugo en un workspace por usuario. Caddy gestiona el acceso y un servicio *spawner* crea workspaces adicionales bajo demanda.

> Es una demostración, no una solución de aislamiento multiusuario lista para producción. Leé las [limitaciones de seguridad](#seguridad-y-alcance) antes de exponerla.

## Componentes

- **Caddy** (`caddy/`): termina HTTPS, presenta el portal de autenticación y dirige las solicitudes al workspace del usuario. La imagen incluye el plugin `caddy-security`.
- **Spawner** (`spawner/`): API FastAPI que, a través de Docker, crea contenedores y volúmenes para los usuarios que aún no tienen un workspace activo.
- **Workspace** (`workspace/`): imagen Debian con code-server, OpenCode y Hugo. Supervisor mantiene activos el editor y el servidor de vista previa. Los archivos del usuario viven en `/home/user/workspace` y persisten en un volumen Docker.
- **Compose** (`docker-compose.yml`): construye las imágenes, crea la red y levanta Caddy, el spawner y un workspace inicial para `user1`.

## Requisitos

- Docker con Docker Compose.
- Conexión a internet para construir las imágenes y descargar las herramientas. La primera compilación puede tardar varios minutos.
- Puertos locales `8080` y `8443` disponibles.
- Una clave de OpenRouter si se desea usar OpenCode con ese proveedor.

Los comandos siguientes se ejecutan **desde esta carpeta**.

## Configuración y arranque

1. Creá el archivo de entorno si todavía no existe:

   ```sh
   cp -n .env.example .env
   ```

2. Editá `.env`. Los valores de ejemplo son:

   | Variable | Uso |
   | --- | --- |
   | `PROJECT=bronson` | Etiqueta utilizada en los nombres de host. |
   | `DOMAIN=localhost` | Dominio utilizado por Caddy y los workspaces. |
   | `OPENROUTER_API_KEY` | Clave que reciben los workspaces para usar OpenRouter; puede quedar vacía si no se utiliza. |

   No compartas ni subas tu `.env` si contiene claves. Las variables exportadas en la shell tienen prioridad sobre las de `.env`. `PROJECT` determina los hosts, pero no cambia el nombre del proyecto Compose, que está fijado como `ai-agent-isolation-workshop`.

3. Validá la configuración y levantá los servicios:

   ```sh
   docker compose config --quiet
   docker compose up --build -d
   ```

   Si Compose advierte que `PROJECT` o `DOMAIN` no están definidos, revisá que `.env` exista en esta carpeta y tenga los valores indicados. Al cambiar variables o configuración, volvé a ejecutar `docker compose up -d`; usá `--build` cuando cambie el contenido de una imagen.

4. Abrí <https://auth.bronson.localhost:8443/>. Con los valores de ejemplo están disponibles:

   | Usuario | Contraseña de demostración |
   | --- | --- |
   | `user1` | `password1!` |
   | `user2` | `password2!` |

   El ingreso tiene dos pasos: credenciales y, luego, contraseña del sandbox. El portal ofrece enlaces al editor y a la vista previa. Las credenciales anteriores son de ejemplo; un volumen de Caddy existente puede contener una base de usuarios ya modificada.

### Direcciones locales

Con `PROJECT=bronson` y `DOMAIN=localhost`:

| Servicio | URL |
| --- | --- |
| Portal de autenticación | <https://auth.bronson.localhost:8443/> |
| Editor | <https://dev.bronson.localhost:8443/> |
| Vista previa Hugo | <https://preview.bronson.localhost:8443/> |

Caddy también escucha HTTP en el puerto `8080` y redirige a HTTPS en `8443`. Los subdominios `*.localhost` deben resolver a la máquina donde se ejecuta el stack.

### Certificado local

Caddy emite certificados con una CA interna, por lo que el navegador puede mostrar una advertencia. Para confiar en esa CA, copiá su certificado e importalo en el almacén de confianza de tu sistema o navegador:

```sh
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./caddy-root.crt
```

Si se elimina el volumen de datos de Caddy, puede generarse otra CA que habrá que volver a confiar.

## Cómo funcionan los workspaces

Compose crea la red Docker `bronson`, `workspace-user1` y el volumen `vol_workspace_user1`. Al acceder mediante los enlaces del portal, Caddy autentica al usuario y dirige `/provision` al spawner. Este utiliza la identidad de la cookie autenticada para reutilizar el contenedor correspondiente o crear `workspace-<usuario>` con el volumen `vol_workspace_<usuario>`. Luego redirige al editor o a la vista previa, según el host desde el que se hizo la solicitud.

Para crear un workspace que aún no existe, usá los enlaces del portal: entrar directamente a la raíz del editor o de la preview no inicia la provisión. El spawner espera a que abra el puerto del editor antes de redirigir, pero no espera a Hugo.

Cada workspace ejecuta code-server en el puerto interno `8080` y Hugo en el `1313`. Caddy los direcciona según la identidad autenticada. Ni los puertos internos de los workspaces ni el puerto `5000` del spawner se publican directamente en el host. Los workspaces dinámicos ya activos no se actualizan automáticamente al reconstruir la imagen o cambiar variables: hay que recrearlos para aplicar esos cambios, conservando sus volúmenes.

### Sitio Hugo de ejemplo

La imagen incluye `workspace/sample-site/`. Al arrancar, `workspace/entrypoint.sh` copia ese ejemplo al volumen si allí no existen `hugo.toml`, `config.toml` **ni** un directorio `content`. Esto incluye el caso de un volumen que solo contiene artefactos como `public/`.

Supervisor ejecuta Hugo desde `/home/user/workspace`, no desde el ejemplo de la imagen. De esta manera, la vista previa refleja los cambios realizados en el editor. Para personalizar el sitio de ejemplo, editá `content/_index.md` y `layouts/index.html` dentro del workspace.

Los volúmenes persisten entre recreaciones: reconstruir la imagen no actualiza automáticamente un sitio existente. Si existe cualquiera de los archivos o directorios mencionados, el arranque deja de sembrar el ejemplo, incluso si el sitio está incompleto. No elimines un volumen sin respaldar antes los archivos que quieras conservar.

## Operación y diagnóstico

```sh
# Estado y logs de los servicios de Compose
docker compose ps
docker compose logs -f caddy spawner workspace

# Procesos del workspace inicial
docker compose exec workspace supervisorctl -c /etc/supervisor/conf.d/supervisord.conf status

# Comprobar Hugo directamente en workspace-user1
docker compose exec workspace curl -sS -o /dev/null -w 'Hugo HTTP %{http_code}\n' http://127.0.0.1:1313/
```

El control de salud del workspace comprueba code-server, no Hugo. Por lo tanto, que el contenedor figure como saludable no garantiza que la preview esté funcionando. Para un workspace dinámico, consultá sus logs con `docker logs workspace-<usuario>`.

Si la preview devuelve **404**, verificá la URL, el usuario y el sitio que hay en su volumen. Para `user1` podés inspeccionarlo sin borrar nada:

```sh
docker compose exec workspace sh -c 'ls -la /home/user/workspace; ls -la /home/user/workspace/layouts'
docker compose logs --tail=100 workspace
```

Si el workspace solo contiene `public/` y no se sembró el ejemplo, comprobá que estés usando la imagen actual y recreá el servicio con `docker compose up --build -d`. Si ya hay archivos de configuración o contenido, revisalos y respaldalos antes de hacer cambios: el arranque no los reemplaza automáticamente por el ejemplo.

### Migrar desde la red anterior

Si ya tenías el stack con la red `ai-agent-isolation-workshop-net`, actualizá los servicios de Compose desde esta carpeta:

```sh
docker compose up -d
```

Compose crea la red `bronson` y recrea los servicios que necesiten cambiar de red. Esto no elimina los volúmenes. Los workspaces dinámicos existentes **no** los administra Compose y pueden seguir en la red anterior: el spawner reutiliza los que ya están ejecutándose y no los mueve automáticamente.

Inspeccioná los contenedores que queden en la red anterior:

```sh
docker network inspect ai-agent-isolation-workshop-net --format '{{range .Containers}}{{println .Name}}{{end}}'
```

Para cada workspace dinámico que quieras conservar activo, conectalo a la red nueva y luego desconectalo de la anterior. Por ejemplo, para `workspace-user2`:

```sh
docker network connect bronson workspace-user2
docker network disconnect ai-agent-isolation-workshop-net workspace-user2
```

Después verificá que el editor y la preview del usuario respondan. Una vez que hayas revisado y migrado todos los contenedores, podés eliminar la red anterior con `docker network rm ai-agent-isolation-workshop-net` si ya no tiene contenedores conectados. No hace falta eliminar los volúmenes de los usuarios.

## Detener el stack y persistencia

```sh
docker compose down
```

Este comando no elimina los volúmenes por defecto. Los workspaces creados dinámicamente por el spawner no son servicios de Compose y no se eliminan con `down`; si siguen conectados, pueden impedir que se elimine la red. Revisá y retirá esos contenedores manualmente cuando ya no se necesiten. Sus volúmenes `vol_workspace_<usuario>` también persisten y se deben gestionar por separado.

Caddy guarda sus datos y configuración en volúmenes de Compose. Evitá `docker compose down -v` o eliminar volúmenes a menos que quieras perder esos datos y hayas hecho los respaldos necesarios.

## Seguridad y alcance

- Las contraseñas incluidas son públicas y solo sirven para demostración local. La misma clave OpenRouter configurada se entrega a los workspaces. No uses estas credenciales ni compartas una clave sensible en un entorno con usuarios no confiables.
- code-server se ejecuta con `--auth none`: Caddy es la barrera de acceso. No publiques directamente el puerto del editor ni el del spawner.
- El spawner tiene acceso al socket de Docker, equivalente a un control muy amplio sobre el host, y comparte una red bridge con los workspaces. El spawner obtiene la identidad de la cookie y confía en que Caddy haya autorizado la solicitud; no verifica por sí mismo la firma del JWT. No se debe considerar esa red una frontera segura frente a workspaces no confiables.
- La configuración aplica límites de recursos, elimina capacidades y usa `no-new-privileges`, pero `runsc`/gVisor está comentado. Estas medidas no constituyen aislamiento estricto entre usuarios.
