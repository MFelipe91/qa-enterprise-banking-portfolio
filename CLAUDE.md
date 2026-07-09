# qa-enterprise-banking-portfolio — contexto para Claude

## Qué es esto

Portafolio de QA Engineer (sector banca/fintech) de Mario Felipe Busqués,
sobre la app de práctica [ParaBank](https://parabank.parasoft.com/parabank).
Repo público: `https://github.com/MFelipe91/qa-enterprise-banking-portfolio`.
Ruta local: `C:\Users\TeckWare\Desktop\Portfolio QA TESTER\qa-enterprise-banking-portfolio`.

Dos capas de testing sobre la misma app + un informe de pentest:

- `tests/` — Selenium + Page Object Model (UI). Fixtures propias en `tests/conftest.py`.
- `api_tests/` — `requests` contra la API REST real (`/services/bank/*`). Fixtures en `api_tests/conftest.py`.
- `pentest-report/` — informe de seguridad profesional (Markdown + PDF generado con reportlab) sobre los hallazgos de ambas suites.

## Decisiones de diseño que NO hay que revertir sin discutirlo

- **`xfail(strict=True)` para defectos reales confirmados** (ej. `TC-FUNC-002`, `TC-API-SEC-001/002/003`): nunca invertir el assert para forzar un verde. El `reason` del marcador documenta el hallazgo con evidencia (verificada con `curl` antes de escribir el test).
- **Cada locator/endpoint fue verificado con `curl` o inspección real del HTML antes de escribir código** — no se adivinan rutas ni ids.
- **`conftest.py` separado por carpeta** (`tests/` vs `api_tests/`), no uno solo en la raíz: un fixture `autouse` que depende de `driver` (Selenium) no debe filtrarse a los tests de API.
- **Credenciales demo (`john`/`demo`) son de una cuenta PÚBLICA compartida** — los tests de saldo comparan deltas inmediatos antes/después, nunca valores absolutos.
- Evidencia automática en fallos inesperados (no en `xfail`): screenshots en `tests/`, JSON de petición/respuesta en `api_tests/`.

## Cómo correr todo

```bash
pip install -r requirements.txt
pytest tests/ api_tests/ -v
```

## Historial relevante (por si se retoma en otra sesión)

- Sesión inicial: se construyó `tests/` (POM + 5 casos OWASP/funcionales).
- Se agregó `api_tests/` (OWASP API Security Top 10) — hallazgo estrella: la API REST no exige autenticación en ningún endpoint (Broken Object Level Authorization, CVSS 9.1).
- Se agregó `pentest-report/` con el informe profesional (CVSS calculado a mano, no generado por herramienta).
- El usuario tiene certificación de Google Cybersecurity y experiencia en labs de Kali/Ubuntu (VirtualBox) — está evaluando un repo NUEVO y separado, enfocado en herramientas de analista de ciberseguridad (SOC/blue team), distinto del enfoque QA/pentest de este repo.
