# AGENTS.md — providers

Repo `aleobb/providers` (rama **`master`**): descarga facturas de portales de servicios y tarjetas (CLI Python + Playwright), y contiene el **agente** que atiende los pedidos de la interfaz web del repo `aleobb/finanzas` y los comandos aprobados de la VM Oracle. Un único usuario: Ale. Idioma de trabajo: **español**. Respuestas concisas y directas.

Este repo mantiene documentación técnica propia: toda su documentación está aquí. Solo la base de datos (esquema, migraciones) y la web las define `aleobb/finanzas`.

## Qué leer según la tarea (no leas todo)
Cada documento tiene `resumen` en el frontmatter y un **TL;DR** por sección.

| Si tu tarea es… | Lee |
|---|---|
| Entender la arquitectura, el CLI, las credenciales, las ejecuciones, el extractor o depurar | `docs/TECNICO.md` |
| Tocar un portal o agregar uno nuevo | `docs/PORTALES.md` |
| Operar la VM, el agente, los workflows, los comandos aprobados o rotar claves | `docs/OPERACIONES.md` |
| Saber por qué algo es como es | el documento del tema (`TECNICO.md`, `PORTALES.md`, `OPERACIONES.md`) y `CHANGELOG.md`; lo anterior está en Git |
| Saber qué falta | [Issues centrales](https://github.com/aleobb/finanzas/issues) |
| Cambios recientes | `CHANGELOG.md` (lo más reciente arriba) |

Índice: `docs/README.md`. Uso rápido y puesta en marcha: `README.md`. `CLAUDE.md` y `.github/copilot-instructions.md` apuntan a este archivo, para las herramientas que no lo leen solas.

## Protocolo de cambios (obligatorio)
- Antes de editar, leer [protocolo común](https://github.com/aleobb/finanzas/blob/main/docs/COLABORACION.md), [Issues centrales](https://github.com/aleobb/finanzas/issues) y [Project](https://github.com/users/aleobb/projects/1). Consultar ramas y PRs de ambos repos. No depender de la memoria del chat.
- Registrar Issue, ejecutor único, alcance, dependencias y estado. Reservar creando sin sobrescribir task/N en finanzas; crear la rama homónima en providers si aplica. Confirmar ausencia de solapamientos y respetar reservas. No retomar una rama ajena sin transferencia explícita. Clones/worktrees separados. Mecánica con el conector o la API de GitHub, scripts de apoyo (`scripts/ia/` en finanzas), conflictos con la principal y cierre de Issues (Estado Terminado y sección Avance, modelo #17): [COLABORACION §5](https://github.com/aleobb/finanzas/blob/main/docs/COLABORACION.md).
- Desarrollar solo dentro del alcance, preservar compatibilidad, publicar commits en rama y abrir PR. No push directo ni force push. Actualizar respecto de la principal, revisar diff y CI, integrar autónomamente por squash cuando esté disponible; no se requiere aprobación de otro agente. No cambiar las autorizaciones operativas existentes.
- Ejecutar las pruebas correspondientes antes del merge. No probar escrituras involuntarias sobre producción. Consultar [contratos](https://github.com/aleobb/finanzas/blob/main/docs/CONTRATOS.md) para cambios compartidos.
- Actualizar documentación afectada. Cada PR agrega su entrada arriba de `CHANGELOG.md` (`## AAAA-MM-DD — Título (#N)`, con `scripts/ia/changelog.py` de finanzas; sin datos privados; COLABORACION §4 de finanzas). No duplicar backlog. Registrar avances y bloqueos en el Issue. Verificar despliegue aplicable y cerrar Issue manualmente solo al completar todos los PRs. Liberar reserva y eliminar rama cuando sea posible.
- Si se interrumpe la sesión, publicar avances, SHA, pruebas y próximo paso; transferir o liberar reserva explícitamente.
- Providers: python -m pytest, git diff --check y `python tools/docs_check.py` si se tocan `.md`; preservar ejecución por consola.

## Reglas de diseño (frontera de proveedores)
- `core/` e `integrations/` son **agnósticos**: sin ramas, búsquedas, etiquetas, nombres de variables de entorno ni casos especiales por nombre de proveedor.
- Lo específico de un portal (login y sesión, opciones de ejecución, navegador, metadatos de credenciales, fechas, nombres de Drive, integraciones propias) va en `providers/<portal>/`.
- El comportamiento opcional se expone por el contrato `Provider` como hooks o capacidades tipadas con defaults genéricos; el core orquesta los hooks (nada de `if provider.name == …`, `hasattr` ni fallbacks por nombre).
- Las integraciones compartidas pasan el comportamiento por el contrato y no importan módulos de portales.
- Al cambiar un portal, buscar en `core/`, `integrations/` y otros portales manejo duplicado o por nombre, y agregar tests que protejan la frontera además del comportamiento.
- Los módulos de test tienen **nombres únicos** en todo el árbol.

## Secretos y archivos sensibles — reglas duras
- **Nunca** escribas tokens, claves ni contraseñas en archivos, commits, docs, logs, memoria ni salida de herramientas. Si Ale pega un token en el chat, úsalo en el entorno del comando y no lo repitas; no clones con el token en la URL guardada (usa `git -c http.extraHeader=…`).
- Nunca imprimas credenciales, cookies, `Authorization` ni JWT: los logs de ejecución solo redactan los secretos que el proceso conoce (`core/redact.py`), no cookies ni otros datos sensibles.
- No agregues credenciales de portales a `.env`.
- `.sessions/`, `.chrome_profile/` y `.credentials/` son sensibles: no borrarlos ni subirlos.
- Documenta secretos solo por **nombre y ubicación**; `tools/docs_check.py` busca patrones de secretos.

## Operar la VM (aprobación humana)
Claude no tiene acceso directo. Para ejecutar algo: insertar una fila en `public.vm_comandos` (`comando`, `motivo`, `timeout_s` 5–1800) con el conector de Supabase; Ale la revisa y aprueba en `/vm-comandos`; el agente la ejecuta una vez y Claude lee `estado`, `codigo_salida` y `salida`. Claude no puede aprobar. Detalle: `docs/OPERACIONES.md` §5.

## Verificar antes de afirmar
- Esquema real: conector de Supabase (`list_tables`, `get_advisors`, `list_migrations`).
- El sandbox alcanza `github.com` y `api.github.com`, no `supabase.co` ni `api.cloudflare.com`.
- Si algo no se pudo verificar, decirlo y marcarlo `⚠ A verificar` en la documentación.

## Perfil del usuario
Ale se define como aficionado en desarrollo y despliegue: no domina GitHub y no quiere depender de tareas manuales complejas. Los pasos manuales (Zero Trust, Oracle) se dan **didácticos y paso a paso, sin códigos internos**.
