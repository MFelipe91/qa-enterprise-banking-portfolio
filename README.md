# QA Enterprise Banking Portfolio — ParaBank

Framework de automatización QA en **Python + Pytest**, sobre la aplicación de
práctica bancaria [ParaBank](https://parabank.parasoft.com/parabank), testeada
en **dos capas de la pirámide de testing**:

- **UI** (`tests/`) — Selenium WebDriver + Page Object Model.
- **API** (`api_tests/`) — `requests` + un cliente de API dedicado, testeando
  el backend REST directamente, sin pasar por el navegador.

Construido como pieza de portafolio para postulación a roles de QA Engineer
en el sector bancario/fintech, con foco en lo que ese sector exige:
**seguridad (OWASP Top 10 y OWASP API Security Top 10)** y **corrección
funcional de operaciones monetarias**, verificadas desde ambas capas para no
depender de una sola fuente de verdad.

> 📄 **[Informe de pentest (PDF)](pentest-report/Informe_Pentest_ParaBank.pdf)** ·
> [versión Markdown](pentest-report/REPORTE_PENTEST_PARABANK.md) — los
> hallazgos de seguridad de este repo, redactados en formato de evaluación
> profesional (resumen ejecutivo, CVSS 3.1 calculado, remediación), no solo
> como comentarios en el código.

## Arquitectura

```
qa-enterprise-banking-portfolio/
├── config.py                    # URLs, credenciales y timeouts compartidos por ambas suites
├── requirements.txt
├── pages/                       # Page Objects (capa UI)
│   ├── base_page.py              # find / find_optional / click / type
│   ├── login_page.py             # Login y logout
│   └── transfer_page.py          # Accounts Overview y Transfer Funds
├── tests/                        # Suite de UI (Selenium)
│   ├── conftest.py                # Fixture del WebDriver + screenshot automático en fallos
│   └── test_banking.py            # Casos de seguridad y funcionales
├── api_tests/                    # Suite de API (requests)
│   ├── conftest.py                # Fixture del cliente HTTP + evidencia JSON en fallos
│   ├── clients/
│   │   ├── base_client.py         # GET/POST con manejo uniforme de errores
│   │   └── parabank_api_client.py # login, cuentas, transferencias, creación de cuentas
│   └── tests/
│       ├── test_api_authorization.py  # OWASP API1: Broken Object Level Authorization
│       ├── test_api_functional.py     # Login y transferencias vía API
│       └── test_api_contracts.py      # Validación de schema de las respuestas
├── pentest-report/
│   └── REPORTE_PENTEST_PARABANK.md    # Hallazgos en formato de evaluación de seguridad profesional
└── .github/workflows/ci.yml      # Corre ambas suites en cada push
```

## Suite de UI (Selenium + Page Object Model)

### Por qué Page Object Model

Cada pantalla de la aplicación se modela como una clase que expone
**acciones de negocio** (`login()`, `transfer()`, `get_error_message()`), no
detalles de Selenium. Los tests leen como escenarios de negocio y no
conocen ni un solo locator: si ParaBank cambia un `id` en el DOM, se corrige
en un único lugar (el Page Object correspondiente), no en cada test que lo usa.

### `BasePage`: por qué existen `find` y `find_optional`

Selenium falla con una excepción cuando un elemento no aparece. Eso es
correcto la mayoría de las veces, pero rompe cualquier test cuyo resultado
esperado sea justamente la **ausencia** de un elemento (por ejemplo:
verificar que un mensaje de error *no* aparece tras un login válido, o que
el panel de éxito de una transferencia *no* aparece tras un monto inválido).

- `find(locator)` — espera visibilidad; si falla, lanza `TimeoutException`
  con el locator y la URL actual en el mensaje, para depurar sin abrir el
  traceback completo de Selenium.
- `find_optional(locator, timeout)` — misma espera, pero retorna `None` en
  vez de lanzar excepción. Es la base de todos los asserts de "esto no
  debería estar visible".
- `click(locator)` — espera `element_to_be_clickable`, no solo visibilidad.
  Un botón puede ser visible y seguir deshabilitado durante una animación;
  esta es una causa clásica de tests intermitentes (flaky) si se usa
  visibilidad en vez de clickabilidad.
- `type(locator, text)` — hace `.clear()` antes de `send_keys()`, evitando
  concatenar sobre un valor precargado por el navegador o un test anterior.

### Esperas AJAX explícitas

`overview.htm` y `transfer.htm` de ParaBank cargan sus datos vía llamadas
AJAX del lado del cliente: la tabla de cuentas y los `<select>` de
transferencia llegan **vacíos** en el HTML inicial (se confirmó inspeccionando
la respuesta real del servidor, no es una suposición). `TransferPage` agrega
esperas explícitas sobre la aparición de filas/opciones antes de leerlas u
operarlas — sin esto, la suite fallaría de forma intermitente dependiendo de
la velocidad de red al ejecutar en CI.

## Casos de prueba

| ID | Nombre | Objetivo (ISTQB) | Referencia OWASP |
|---|---|---|---|
| TC-SEC-001 | SQL Injection en login | Resistencia a inyección en un punto de entrada no confiable: sin bypass de autenticación y sin fuga de errores internos (stack traces) | A03:2021 – Injection |
| TC-SEC-002 | Sesión inválida tras logout | El control de acceso a páginas protegidas se aplica en el servidor, no solo se oculta en el cliente | A01:2021 – Broken Access Control |
| TC-SEC-003 | No enumeración de usuarios | El mensaje de error de login no distingue entre "usuario no existe" y "contraseña incorrecta" | A07:2021 – Identification and Authentication Failures |
| TC-FUNC-001 | Transferencia válida actualiza saldo | Camino feliz de la operación core del negocio, verificado por efecto real en el saldo (no solo por mensaje de UI) | — |
| TC-FUNC-002 | Monto negativo es rechazado | Partición de equivalencia inválida sobre el campo `amount`; el sistema no debe procesar un valor fuera del dominio de negocio | — |

### Hallazgo documentado: transferencias con monto negativo

`TC-FUNC-002` está marcado como `xfail(strict=True)`: **ParaBank sí procesa
transferencias con monto negativo entre cuentas distintas** en lugar de
rechazarlas (confirmado tanto por UI como por una llamada directa al
endpoint `services_proxy/bank/transfer`, que respondió `HTTP 200` y ejecutó
el movimiento). El efecto de negocio es que un monto negativo invierte el
sentido real del dinero: equivale a mover fondos de la cuenta "destino" hacia
la "origen" sin que el dueño de la cuenta destino haya autorizado nada — un
defecto de lógica de negocio, no solo de validación de formulario.

Se optó deliberadamente por **no invertir el assert** para simular una
transferencia "exitosa": eso ocultaría el defecto real detrás de un test en
verde. `xfail(strict=True)` dentro de Pytest hace lo contrario: reporta el
hallazgo en cada corrida de la suite (evidencia auditable en CI) sin romper
el pipeline, y si ParaBank llegara a corregirlo, el test pasaría a `XPASS`,
que con `strict=True` se reporta como **fallo** — forzando a actualizar el
test en vez de dejar pasar el cambio en silencio.

### Hallazgo documentado: sin protección de fuerza bruta

`TC-SEC-003` se limita deliberadamente a probar **no enumeración de
usuarios**, no bloqueo de cuenta. ParaBank —al ser una aplicación de
práctica— no implementa rate-limiting ni bloqueo tras intentos fallidos
repetidos. En una auditoría real este sería un hallazgo a reportar por
separado (riesgo de fuerza bruta sin mitigación), pero automatizarlo como
test binario pass/fail no aporta valor sobre un sistema donde ya se sabe que
el control no existe.

## Suite de API (requests)

### Por qué un cliente de API dedicado

`api_tests/clients/parabank_api_client.py` cumple, para la API, el mismo rol
que los Page Objects cumplen para la UI: los tests nunca arman URLs ni leen
`response.json()` a mano — llaman `api_client.login(...)`, `api_client.transfer(...)`,
métodos con nombre de negocio. A diferencia de las Page Objects, acá no hay
una clase por pantalla: es una sola clase para todos los endpoints, porque
es una API plana de un puñado de recursos relacionados (login, cuentas,
transferencias); separarla en más clases habría sido complejidad sin
beneficio real.

Todas las rutas de la API (`/login/{user}/{pass}`, `/customers/{id}/accounts`,
`/accounts/{id}`, `/transfer`, `/createAccount`) fueron verificadas con
`curl` antes de escribir una sola línea de cliente — igual que los locators
de la suite de UI, no son rutas supuestas.

### Casos de prueba — API

| ID | Nombre | Objetivo (ISTQB) | Referencia |
|---|---|---|---|
| TC-API-SEC-001 | Acceso a cuenta ajena sin autenticación | Un cliente no debería poder leer el saldo de una cuenta que no le pertenece solo por conocer su ID | OWASP API1:2023 – Broken Object Level Authorization |
| TC-API-SEC-002 | Transferencia sin autenticación | La operación más sensible del negocio no debería ejecutarse sin identidad autenticada | OWASP API1:2023 / API2:2023 |
| TC-API-SEC-003 | Creación de cuenta para cliente ajeno | Solo el propio cliente debería poder abrir cuentas asociadas a su ID | OWASP API1:2023 |
| TC-API-FUNC-001 / 002 | Login válido / inválido vía API | Camino feliz y rechazo, verificados directamente contra el backend | — |
| TC-API-FUNC-003 | Transferencia válida actualiza saldo (API) | Misma operación crítica que TC-FUNC-001, confirmada desde una segunda capa independiente | — |
| TC-API-CONTRACT-001 / 002 | Schema de `/accounts` y `/login` | La estructura de la respuesta (campos y tipos) no cambia de forma inadvertida | — |

### Hallazgo estrella: la API no aplica autorización en ningún endpoint

Los tres casos `TC-API-SEC-*` están marcados `xfail(strict=True)` porque
documentan un defecto real, confirmado primero con `curl` y luego con la
suite: **ningún endpoint de la API REST de ParaBank exige autenticación**.
Con solo conocer (o adivinar) un `accountId` o `customerId`:

```
GET  /services/bank/customers/{id}/accounts   → 200, expone TODOS los saldos de ese cliente
GET  /services/bank/accounts/{id}             → 200, cuenta de un cliente distinto, sin permiso alguno
POST /services/bank/transfer?...              → 200, transferencia ejecutada sin login
POST /services/bank/createAccount?...         → 200, cuenta nueva creada sin login
```

En términos de [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/),
esto es **API1:2023 – Broken Object Level Authorization**, la categoría #1
de vulnerabilidades en APIs a nivel mundial. Es, además, el mismo principio
de "documentar el defecto real en vez de forzar un verde" que ya se aplicó
en `TC-FUNC-002`: cada test explica en su `reason` de `xfail` qué se
verificó y cómo, para que quede como evidencia auditable en cada corrida de
CI, no como una nota aparte que se desactualiza.

## Limitación conocida del entorno de pruebas

Las credenciales por defecto (`john` / `demo`) corresponden a una cuenta
demo **pública y compartida** por miles de personas practicando testing
simultáneamente en todo el mundo. Los tests funcionales están diseñados para
minimizar el impacto de esa concurrencia —leyendo saldos inmediatamente antes
y después de la propia operación, y validando el *delta* provocado en vez de
valores absolutos— pero no pueden eliminarlo del todo. Es una limitación
del entorno público de ParaBank, no del framework: en un pipeline real de un
banco, esto se resolvería contra un entorno de pruebas aislado con datos
sintéticos propios.

Adicionalmente, `TC-API-SEC-003` crea una cuenta nueva en la base demo
compartida cada vez que corre (es, literalmente, el defecto que el test
documenta: la API la crea sin pedir nada a cambio). Es el mismo tipo de
efecto colateral que miles de personas generan a diario practicando en este
entorno público — no un side effect introducido por el framework.

## Cómo ejecutar

```bash
pip install -r requirements.txt
pytest tests/ api_tests/ -v
```

También se pueden correr por separado: `pytest tests/ -v` (solo UI, ~1-2 min)
o `pytest api_tests/ -v` (solo API, ~20 segundos) — la diferencia de tiempo
es en sí misma una buena forma de explicar en una entrevista por qué una
suite de API complementa a una de UI en vez de reemplazarla.

Variables de entorno soportadas (todas opcionales, ver `config.py`):

| Variable | Default |
|---|---|
| `PARABANK_BASE_URL` | `https://parabank.parasoft.com/parabank` |
| `PARABANK_USERNAME` | `john` |
| `PARABANK_PASSWORD` | `demo` |
| `HEADLESS` | `true` (solo afecta a `tests/`, la suite de UI) |

Para ver el navegador durante la ejecución local de la suite de UI:

```bash
HEADLESS=false pytest tests/ -v
```

## Evidencia automática de fallos

Ambas suites capturan evidencia automáticamente cuando un test falla de
forma **inesperada** (no aplica a los `xfail` documentados: esos ya están
explicados en el propio código). El mecanismo es el mismo principio aplicado
a lo que tiene sentido en cada capa:

- **UI** (`tests/conftest.py`) — un screenshot (`.png`) del estado exacto
  del navegador, en `screenshots/`.
- **API** (`api_tests/conftest.py`) — un JSON con la última petición y
  respuesta HTTP (método, URL, parámetros, status code, body), en
  `api_tests/evidence/`. No tiene sentido "una foto" de una API sin interfaz
  visual; lo que un desarrollador necesita para reproducir el bug es
  exactamente ese par petición/respuesta.

Ninguna de las dos carpetas se versiona (están en `.gitignore`, igual que
`reports/`): son artefactos generados en cada corrida, no código fuente.

### Detalle técnico: `conftest.py` de UI

Esto requiere resolver un problema de orden: Pytest solo sabe si un test
falló *después* de que terminó, pero para ese momento el fixture `driver` ya
cerró el navegador. Por eso `tests/conftest.py` implementa también el hook
`pytest_runtest_makereport`, que intercepta el resultado de cada test
mientras el navegador **todavía está abierto**, y lo deja disponible para
que el fixture de screenshot lo consulte antes de que Selenium haga el
teardown.

### Detalle técnico: `conftest.py` de API

Acá no hay problema de orden que resolver: `last_response` queda guardado en
memoria en el `ParaBankApiClient` en el momento mismo en que se hizo la
petición, y cerrar la sesión HTTP después no borra esos datos —a diferencia
de cerrar un proceso de navegador, que sí impide tomar una screenshot nueva—.
Por eso el fixture `capturar_evidencia_en_fallo` no necesita el mismo truco
de dependencias explícitas que sí necesita el de UI.

### Por qué dos `conftest.py` en vez de uno en la raíz

Un `conftest.py` en la raíz del repo aplicaría a **todo** el árbol de tests,
incluyendo `api_tests/`. Como el fixture de screenshot es `autouse=True` y
depende de `driver`, cada test de API terminaría levantando un Chrome
innecesariamente solo para satisfacer esa dependencia. Pytest resuelve
fixtures por cercanía: un `conftest.py` dentro de `tests/` solo aplica a los
tests que viven ahí, así que cada suite queda con exactamente las fixtures
que necesita y ninguna de las que no.

## CI/CD

`.github/workflows/ci.yml` ejecuta **ambas suites** (`tests/` y `api_tests/`)
en cada `push` y `pull_request`, publicando el reporte JUnit XML combinado
como artefacto del workflow. Chrome se instala una sola vez en el runner y
solo lo usa la suite de UI; la de API corre sobre el mismo runner sin
necesitarlo.

## Stack

- Python 3.11
- Selenium WebDriver 4.x (suite de UI)
- `requests` (suite de API)
- `jsonschema` (validación de contrato/schema)
- Pytest 7.x
- `webdriver-manager` (gestión automática de ChromeDriver, sin instalación manual)
- GitHub Actions
