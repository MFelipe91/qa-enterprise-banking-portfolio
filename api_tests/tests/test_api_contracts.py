"""
Tests de contrato (schema) de la API REST de ParaBank.

Objetivo ISTQB: un test funcional verifica que un VALOR sea correcto; un
test de contrato verifica que la ESTRUCTURA de la respuesta (qué campos
existen y de qué tipo son) no cambie de forma inadvertida. Es la defensa
contra el escenario más común en integraciones reales: el backend cambia un
campo de nombre o de tipo, ningún assert de valor lo detecta porque nadie
prueba ESE campo puntual, y el consumidor de la API (una app móvil, otro
servicio) se rompe en producción sin que la suite lo haya visto venir.
"""

import jsonschema
import pytest

from config import VALID_CUSTOMER_ID, VALID_PASSWORD, VALID_USERNAME

ACCOUNT_SCHEMA = {
    "type": "object",
    "required": ["id", "customerId", "type", "balance"],
    "properties": {
        "id": {"type": "integer"},
        "customerId": {"type": "integer"},
        "type": {"type": "string", "enum": ["CHECKING", "SAVINGS", "LOAN"]},
        "balance": {"type": "number"},
    },
}

CUSTOMER_SCHEMA = {
    "type": "object",
    "required": ["id", "firstName", "lastName", "address", "phoneNumber", "ssn"],
    "properties": {
        "id": {"type": "integer"},
        "firstName": {"type": "string"},
        "lastName": {"type": "string"},
        "address": {
            "type": "object",
            "required": ["street", "city", "state", "zipCode"],
        },
    },
}


class TestContratosDeRespuesta:
    def test_tc_api_contract_001_cuenta_cumple_schema_esperado(self, api_client):
        """
        TC-API-CONTRACT-001 — /accounts/{id} cumple el schema esperado.

        Objetivo ISTQB: garantizar que cualquier cuenta devuelta por la API
        —sin importar su tipo (CHECKING/SAVINGS/LOAN) ni su saldo— siempre
        trae los mismos campos, con los mismos tipos, para que un consumidor
        de la API pueda confiar en su forma sin sorpresas.
        """
        cuentas = api_client.body(api_client.get_accounts(VALID_CUSTOMER_ID))
        primera_cuenta_id = cuentas[0]["id"]
        cuerpo = api_client.body(api_client.get_account(primera_cuenta_id))

        try:
            jsonschema.validate(instance=cuerpo, schema=ACCOUNT_SCHEMA)
        except jsonschema.ValidationError as error:
            pytest.fail(
                f"La respuesta de /accounts/{{id}} no cumple el contrato "
                f"esperado: {error.message}. Respuesta completa: {cuerpo}"
            )

    def test_tc_api_contract_002_login_cumple_schema_esperado(self, api_client):
        """
        TC-API-CONTRACT-002 — /login/{user}/{pass} cumple el schema esperado.

        Objetivo ISTQB: la respuesta de login expone datos personales
        (nombre, dirección, SSN); validar su estructura ayuda a detectar
        tanto cambios accidentales de contrato como campos nuevos que
        empiecen a filtrarse sin que nadie lo haya decidido a propósito.
        """
        cuerpo = api_client.body(api_client.login(VALID_USERNAME, VALID_PASSWORD))

        try:
            jsonschema.validate(instance=cuerpo, schema=CUSTOMER_SCHEMA)
        except jsonschema.ValidationError as error:
            pytest.fail(
                f"La respuesta de /login no cumple el contrato esperado: "
                f"{error.message}. Respuesta completa: {cuerpo}"
            )
