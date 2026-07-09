"""
Tests funcionales de la API REST de ParaBank.

Complementan —no repiten— los tests de UI: acá se valida la lógica de
negocio directamente contra el backend, sin la latencia ni la fragilidad de
renderizar una página. Es la misma razón por la que esta suite corre en
segundos mientras que tests/test_banking.py corre en minutos.
"""

from config import (
    INVALID_PASSWORD,
    VALID_CUSTOMER_ID,
    VALID_PASSWORD,
    VALID_USERNAME,
)


class TestLogin:
    def test_tc_api_func_001_login_valido_devuelve_datos_del_cliente(self, api_client):
        """
        TC-API-FUNC-001 — Login válido vía API.

        Objetivo ISTQB: camino feliz de autenticación; la respuesta debe
        traer los datos del cliente autenticado con el ID esperado.
        """
        response = api_client.login(VALID_USERNAME, VALID_PASSWORD)
        cuerpo = api_client.body(response)

        assert response.status_code == 200, (
            f"Se esperaba 200 con credenciales válidas, se obtuvo "
            f"{response.status_code}: {cuerpo}"
        )
        assert cuerpo["id"] == VALID_CUSTOMER_ID, (
            f"El login devolvió un customerId inesperado: {cuerpo}"
        )

    def test_tc_api_func_002_login_invalido_es_rechazado(self, api_client):
        """
        TC-API-FUNC-002 — Login inválido vía API.

        Objetivo ISTQB: con contraseña incorrecta, la API no debe devolver
        un 200 ni datos del cliente bajo ninguna circunstancia.
        """
        response = api_client.login(VALID_USERNAME, INVALID_PASSWORD)

        assert response.status_code != 200, (
            f"Se esperaba un rechazo (4xx) con contraseña inválida, se "
            f"obtuvo {response.status_code}."
        )


class TestTransferenciaFuncional:
    def test_tc_api_func_003_transferencia_valida_actualiza_saldo(self, api_client):
        """
        TC-API-FUNC-003 — Transferencia válida actualiza el saldo (vía API).

        Objetivo ISTQB: versión a nivel de API del mismo caso de negocio que
        TC-FUNC-001 valida por UI (ver tests/test_banking.py). Confirmar el
        mismo comportamiento crítico desde ambas capas reduce el riesgo de
        que un bug de UI oculte —o simule— un problema real de backend.

        Mismo criterio que en TC-FUNC-001 sobre saldos: se lee el saldo
        inmediatamente antes y después de la propia operación, y se valida
        el DELTA —no un valor absoluto— porque la cuenta demo es compartida.
        """
        cuentas = api_client.body(api_client.get_accounts(VALID_CUSTOMER_ID))
        cuenta_origen, cuenta_destino = cuentas[0]["id"], cuentas[1]["id"]

        saldo_antes = api_client.body(api_client.get_account(cuenta_origen))["balance"]

        transferencia = api_client.transfer(cuenta_origen, cuenta_destino, 1)
        assert transferencia.status_code == 200, (
            f"La transferencia debería completarse con 200, se obtuvo "
            f"{transferencia.status_code}: {api_client.body(transferencia)}"
        )

        saldo_despues = api_client.body(api_client.get_account(cuenta_origen))["balance"]
        delta = round(saldo_antes - saldo_despues, 2)

        assert delta == 1, (
            f"El saldo de la cuenta {cuenta_origen} debería bajar exactamente "
            f"$1 tras la transferencia. Antes: {saldo_antes}, Después: "
            f"{saldo_despues}, Delta observado: {delta}."
        )
