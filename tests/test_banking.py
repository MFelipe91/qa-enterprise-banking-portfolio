"""
Suite de automatización QA para ParaBank (https://parabank.parasoft.com/parabank).

Cubre dos frentes, alineados a objetivos de testing según ISTQB:

  - Seguridad perimetral (TC-SEC-*): validan controles de autenticación y
    gestión de sesión frente a ataques comunes del OWASP Top 10.
  - Funcionalidad crítica de negocio (TC-FUNC-*): validan que la operación
    core de un banco —mover dinero entre cuentas— se comporta correctamente
    tanto en el camino feliz como ante datos inválidos.

Nota sobre el entorno de pruebas: "john"/"demo" es una cuenta demo PÚBLICA y
COMPARTIDA por miles de personas que practican testing simultáneamente. Los
tests funcionales están diseñados para minimizar el impacto de esa
concurrencia (ver comentarios en TC-FUNC-001), pero no pueden eliminarlo por
completo: es una limitación conocida y aceptada del entorno, no del framework.
"""

import pytest

from pages.login_page import LoginPage
from pages.transfer_page import TransferPage
from config import VALID_USERNAME, VALID_PASSWORD, INVALID_USERNAME, INVALID_PASSWORD, BASE_URL

# Frases específicas de fugas de información reales (stack traces, nombres de
# driver/ORM). Se evita a propósito usar palabras sueltas como "sql" o
# "exception", que aparecen en textos legítimos de la propia UI (por ejemplo
# mensajes de error genéricos) y producirían falsos positivos.
INTERNAL_ERROR_LEAK_PHRASES = [
    "java.sql",
    "caused by:",
    "at org.springframework",
    "at org.hibernate",
    "sqlexception",
    "syntax error in sql statement",
]

# Payloads clásicos de SQL Injection para bypass de autenticación (OWASP A03).
SQLI_PAYLOADS = [
    "' OR '1'='1",
    "admin'--",
]


class TestSeguridad:
    """Casos de seguridad perimetral: autenticación y gestión de sesión."""

    @pytest.mark.parametrize("sqli_payload", SQLI_PAYLOADS)
    def test_tc_sec_001_sql_injection_en_login(self, driver, sqli_payload):
        """
        TC-SEC-001 — Seguridad perimetral OWASP (SQL Injection, A03:2021).

        Objetivo ISTQB: verificar que la aplicación resiste ataques de
        inyección en un punto de entrada no confiable (formulario de login),
        cumpliendo dos propiedades de seguridad independientes:

          1. Confidencialidad/Integridad de autenticación: el payload no debe
             lograr un bypass (no debe otorgar una sesión autenticada).
          2. No exposición de información interna: la respuesta del servidor
             ante el intento no debe filtrar detalles de implementación
             (stack traces de SQL/ORM) que faciliten ataques posteriores.
        """
        login_page = LoginPage(driver).open()
        login_page.login(sqli_payload, sqli_payload)

        assert not login_page.is_logged_in(), (
            f"Bypass de autenticación detectado con el payload {sqli_payload!r}: "
            "la sesión quedó autenticada."
        )

        page_source_lower = driver.page_source.lower()
        filtraciones = [
            frase for frase in INTERNAL_ERROR_LEAK_PHRASES
            if frase in page_source_lower
        ]
        assert not filtraciones, (
            f"El servidor filtró detalles internos ante el payload "
            f"{sqli_payload!r}: se encontraron las frases {filtraciones}"
        )

    def test_tc_sec_002_sesion_invalida_tras_logout(self, driver):
        """
        TC-SEC-002 — Gestión de sesión / control de acceso roto (OWASP A01:2021).

        Objetivo ISTQB: verificar que, tras cerrar sesión, una página
        previamente protegida deja de ser accesible mediante navegación
        DIRECTA a su URL (no mediante el botón "atrás" del navegador, que
        solo prueba el caché del navegador y no el control de acceso real
        del servidor).
        """
        login_page = LoginPage(driver).open()
        login_page.login(VALID_USERNAME, VALID_PASSWORD)
        assert login_page.is_logged_in(), "El login con credenciales válidas debería iniciar sesión."

        protected_url = f"{BASE_URL}/overview.htm"
        driver.get(protected_url)
        assert login_page.is_logged_in(), "La cuenta de prueba debería tener acceso a overview.htm mientras la sesión está activa."

        login_page.logout()

        # Navegación DIRECTA a la URL protegida capturada antes del logout,
        # sin usar driver.back(), para probar el control de acceso del
        # servidor y no el historial del navegador.
        driver.get(protected_url)

        assert not login_page.is_logged_in(), (
            "Vulnerabilidad de sesión: la página protegida siguió siendo "
            "accesible tras el logout sin exigir re-autenticación."
        )
        assert login_page.find(login_page.USERNAME_INPUT) is not None, (
            "Tras el logout, navegar a una URL protegida debería mostrar "
            "nuevamente el formulario de login."
        )

    def test_tc_sec_003_no_enumeracion_de_usuarios(self, driver):
        """
        TC-SEC-003 — Prevención de enumeración de usuarios (OWASP A07:2021).

        Objetivo ISTQB: dado que ParaBank —al ser una aplicación de práctica—
        no implementa bloqueo de cuenta tras intentos fallidos, este caso
        acota el alcance de "fuerza bruta" a una propiedad verificable y
        significativa: el mensaje de error de login debe ser IDÉNTICO tanto
        para un usuario que existe (con contraseña incorrecta) como para uno
        que no existe. Si los mensajes difirieran, un atacante podría
        enumerar usernames válidos como paso previo a un ataque de fuerza
        bruta dirigido.
        """
        login_page = LoginPage(driver).open()
        login_page.login(VALID_USERNAME, INVALID_PASSWORD)
        mensaje_usuario_existente = login_page.get_error_message()

        login_page.open()
        login_page.login(INVALID_USERNAME, INVALID_PASSWORD)
        mensaje_usuario_inexistente = login_page.get_error_message()

        assert mensaje_usuario_existente is not None, (
            "Se esperaba un mensaje de error al usar una contraseña incorrecta "
            "con un usuario existente."
        )
        assert mensaje_usuario_inexistente is not None, (
            "Se esperaba un mensaje de error al usar un usuario inexistente."
        )
        assert mensaje_usuario_existente == mensaje_usuario_inexistente, (
            "Posible enumeración de usuarios: el mensaje de error difiere "
            f"entre usuario existente ({mensaje_usuario_existente!r}) y "
            f"usuario inexistente ({mensaje_usuario_inexistente!r})."
        )


class TestTransferenciaDeFondos:
    """Casos funcionales de la operación core del negocio: transferir fondos."""

    def test_tc_func_001_transferencia_valida_actualiza_saldo(self, driver):
        """
        TC-FUNC-001 — Transferencia válida entre cuentas propias.

        Objetivo ISTQB: prueba funcional de caja negra sobre el camino feliz
        de la operación más crítica del negocio. Se verifica tanto la
        confirmación visual de éxito como el efecto real en el saldo de la
        cuenta origen.

        Nota sobre el oráculo de la prueba: como la cuenta "john"/"demo" es
        compartida por miles de personas en simultáneo, NO se asertan saldos
        absolutos (podrían cambiar entre la lectura "antes" y "después" por
        transferencias de terceros). Se lee el saldo inmediatamente antes y
        después de la propia transferencia, minimizando la ventana de
        concurrencia, y se valida el DELTA exacto provocado por ella.
        """
        monto_transferencia = 1.00

        login_page = LoginPage(driver).open()
        login_page.login(VALID_USERNAME, VALID_PASSWORD)
        assert login_page.is_logged_in(), "Precondición: el login debe ser exitoso para poder transferir."

        transfer_page = TransferPage(driver).open_overview()
        cuenta_origen, cuenta_destino = transfer_page.get_first_two_account_ids()
        saldo_origen_antes = transfer_page.get_account_balance(cuenta_origen)

        transfer_page.open_transfer()
        transfer_page.transfer(monto_transferencia, cuenta_origen, cuenta_destino)

        assert transfer_page.is_transfer_successful(), (
            f"La transferencia de ${monto_transferencia} entre las cuentas propias "
            f"{cuenta_origen} -> {cuenta_destino} debería completarse exitosamente."
        )

        transfer_page.open_overview()
        saldo_origen_despues = transfer_page.get_account_balance(cuenta_origen)
        delta = round(saldo_origen_antes - saldo_origen_despues, 2)

        assert delta == monto_transferencia, (
            f"El saldo de la cuenta origen {cuenta_origen} debería disminuir "
            f"exactamente ${monto_transferencia} tras la transferencia. "
            f"Antes: ${saldo_origen_antes}, Después: ${saldo_origen_despues}, "
            f"Delta observado: ${delta}."
        )

    @pytest.mark.xfail(
        reason=(
            "Defecto confirmado en ParaBank: un monto negativo SÍ se procesa "
            "como transferencia exitosa entre cuentas distintas (verificado "
            "también fuera de la UI, con una llamada directa a "
            "services_proxy/bank/transfer, que respondió HTTP 200 y ejecutó "
            "el movimiento). Efecto de negocio: al ser fromAccountId y "
            "toAccountId simétricos en la operación, un monto negativo "
            "invierte el sentido real del dinero — equivale a transferir "
            "+$50 de 'cuenta_destino' hacia 'cuenta_origen' sin que el dueño "
            "de 'cuenta_destino' haya autorizado nada. Se documenta como "
            "xfail (no se invierte el assert ni se elimina el caso) para que "
            "la suite señale el defecto en cada corrida sin romper el "
            "pipeline; con strict=True, si ParaBank llegara a corregirlo, "
            "pytest reportará el XPASS como fallo para forzar la actualización "
            "de este test."
        ),
        strict=True,
    )
    def test_tc_func_002_transferencia_monto_negativo_es_rechazada(self, driver):
        """
        TC-FUNC-002 — Transferencia con monto inválido (negativo) es rechazada.

        Objetivo ISTQB: prueba funcional de valores límite / partición de
        equivalencia inválida sobre el campo "amount". Un monto negativo no
        representa una operación bancaria válida (no es un "retiro", es un
        valor fuera del dominio del negocio) y el sistema debería rechazarla
        en lugar de completarla silenciosamente. Ver el `reason` del marcador
        `xfail` de este test para el detalle del defecto real encontrado.
        """
        login_page = LoginPage(driver).open()
        login_page.login(VALID_USERNAME, VALID_PASSWORD)
        assert login_page.is_logged_in(), "Precondición: el login debe ser exitoso para poder transferir."

        transfer_page = TransferPage(driver).open_overview()
        cuenta_origen, cuenta_destino = transfer_page.get_first_two_account_ids()

        transfer_page.open_transfer()
        transfer_page.transfer(-50, cuenta_origen, cuenta_destino)

        assert not transfer_page.is_transfer_successful(), (
            "Un monto de transferencia negativo (-50) no debería procesarse "
            "como una transferencia exitosa."
        )
        assert transfer_page.find_optional(transfer_page.ERROR_PANEL, timeout=5) is not None, (
            "Ante un monto inválido, la UI debería mostrar el panel de error "
            "en lugar de fallar silenciosamente sin retroalimentación al usuario."
        )
