"""
Configuración centralizada del framework de automatización QA.

Todos los valores dependientes del entorno (URL, credenciales, timeouts) viven
en este único módulo para que ni los Page Objects ni los tests tengan datos
hardcodeados dispersos por el código. Esto además permite sobreescribir
cualquier valor mediante variables de entorno en CI sin tocar el código fuente.
"""

import os

# URL base de la aplicación bajo prueba (AUT - Application Under Test)
BASE_URL = os.getenv("PARABANK_BASE_URL", "https://parabank.parasoft.com/parabank")

# URL base de la API REST de ParaBank (distinta de la UI: no es la misma ruta
# "services_proxy" que usa el front-end vía AJAX, sino la API pública real
# documentada, verificada directamente con curl antes de construir los tests).
API_BASE_URL = f"{BASE_URL}/services/bank"

# ID del cliente demo (john/demo) en la base de datos de ParaBank. Se usa en
# los tests de API para pedir SUS PROPIAS cuentas de forma legítima; el
# hallazgo de seguridad (ver api_tests/) es que la API no exige que el
# "customerId" de la URL coincida con quien está haciendo la petición.
VALID_CUSTOMER_ID = 12212

# Credenciales de una cuenta demo pública y persistente de ParaBank.
#
# IMPORTANTE — limitación conocida del entorno de pruebas:
# "john"/"demo" es una cuenta COMPARTIDA usada por miles de personas que
# practican automatización en todo el mundo. Sus saldos cambian constantemente
# por transferencias de terceros ejecutadas en paralelo a las nuestras.
# Por eso los tests funcionales de este framework NUNCA asertan saldos
# absolutos: solo el DELTA provocado por la propia transferencia, leído
# inmediatamente antes y después de ejecutarla (ver TC-FUNC-001).
VALID_USERNAME = os.getenv("PARABANK_USERNAME", "john")
VALID_PASSWORD = os.getenv("PARABANK_PASSWORD", "demo")

# Credenciales inválidas reutilizables en tests negativos y de seguridad
INVALID_USERNAME = "usuario_inexistente_9x7z"
INVALID_PASSWORD = "password_incorrecta_123"

# Tiempo máximo (segundos) de espera explícita para elementos dinámicos.
# ParaBank carga tablas de cuentas y selects de transferencia vía AJAX, por lo
# que este valor debe ser generoso para no producir falsos negativos en CI.
DEFAULT_TIMEOUT = 10

# Ejecutar el navegador sin interfaz gráfica. Por defecto activado, ya que es
# el modo requerido en el pipeline de CI (GitHub Actions no tiene entorno gráfico).
HEADLESS = os.getenv("HEADLESS", "true").lower() == "true"
