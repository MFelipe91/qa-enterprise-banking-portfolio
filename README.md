# QA Enterprise Banking Portfolio — ParaBank

Framework de automatización QA construido en **Python + Selenium WebDriver +
Pytest**, siguiendo el patrón **Page Object Model (POM)**, sobre la
aplicación de práctica bancaria [ParaBank](https://parabank.parasoft.com/parabank).

Construido como pieza de portafolio para postulación a roles de QA Engineer
en el sector bancario/fintech, con foco en dos pilares que ese sector exige:
**seguridad perimetral (OWASP)** y **corrección funcional de operaciones
monetarias**.

## Arquitectura

```
qa-enterprise-banking-portfolio/
├── config.py              # BASE_URL, credenciales y timeouts (vía env vars)
├── conftest.py             # Fixture del WebDriver + captura automática de screenshots en fallos
├── requirements.txt
├── pages/
│   ├── base_page.py        # find / find_optional / click / type
│   ├── login_page.py       # Login y logout
│   └── transfer_page.py    # Accounts Overview y Transfer Funds
├── tests/
│   └── test_banking.py     # Casos de seguridad y funcionales
└── .github/workflows/ci.yml
```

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

## Cómo ejecutar

```bash
pip install -r requirements.txt
pytest tests/ -v
```

Variables de entorno soportadas (todas opcionales, ver `config.py`):

| Variable | Default |
|---|---|
| `PARABANK_BASE_URL` | `https://parabank.parasoft.com/parabank` |
| `PARABANK_USERNAME` | `john` |
| `PARABANK_PASSWORD` | `demo` |
| `HEADLESS` | `true` |

Para ver el navegador durante la ejecución local:

```bash
HEADLESS=false pytest tests/ -v
```

## Evidencia automática de fallos (screenshots)

`conftest.py` define un fixture `autouse` (`capturar_screenshot_en_fallo`) que
se activa en **cualquier** test de la suite sin que cada uno tenga que
pedirlo explícitamente. Cuando un test falla de forma **inesperada** —no
aplica a `TC-FUNC-002`, que está documentado como `xfail`—, guarda un
`.png` del estado exacto del navegador en `screenshots/`, con el nombre del
test que falló (ej. `screenshots/test_tc_sec_001_sql_injection_en_login[admin'--].png`).

Técnicamente, esto requiere resolver un problema de orden: Pytest solo sabe
si un test falló *después* de que terminó, pero para ese momento el fixture
`driver` ya cerró el navegador. Por eso `conftest.py` implementa también el
hook `pytest_runtest_makereport`, que intercepta el resultado de cada test
mientras el navegador **todavía está abierto**, y lo deja disponible para
que el fixture de screenshot lo consulte antes de que Selenium haga el
teardown.

La carpeta `screenshots/` no se versiona (está en `.gitignore`, igual que
`reports/`): es un artefacto generado en cada corrida, no código fuente.

## CI/CD

`.github/workflows/ci.yml` ejecuta la suite completa en Chrome headless en
cada `push` y `pull_request`, publicando el reporte JUnit XML como artefacto
del workflow.

## Stack

- Python 3.11
- Selenium WebDriver 4.x
- Pytest 7.x
- `webdriver-manager` (gestión automática de ChromeDriver, sin instalación manual)
- GitHub Actions
