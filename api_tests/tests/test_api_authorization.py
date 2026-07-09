"""
Tests de autorización de la API REST de ParaBank — OWASP API Security Top 10.

Objetivo ISTQB: verificar que la API aplica control de acceso a nivel de
objeto (cada cliente solo debería poder operar sobre SUS PROPIOS recursos),
no solo que "funciona". Los tres casos de este archivo están marcados como
`xfail(strict=True)`: son defectos REALES y confirmados —verificados también
fuera de Pytest, con curl, antes de escribir un solo test—, no fallas del
framework. Se documentan así por la misma razón que TC-FUNC-002 en
tests/test_banking.py: invertir el assert para forzar un verde ocultaría el
hallazgo real detrás de un resultado que parece "todo bien".

Referencia: OWASP API Security Top 10 2023 — API1: Broken Object Level
Authorization (la categoría #1 de vulnerabilidades en APIs a nivel mundial).
https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/

Nota de entorno: ninguno de estos tests envía cookie de sesión ni header de
autenticación alguno —a propósito—, porque el punto es demostrar que la API
ni siquiera los exige.
"""

import pytest

from config import VALID_CUSTOMER_ID

# Cuenta perteneciente a OTRO cliente de la base demo compartida (confirmado
# con curl: customerId 12545, distinto de VALID_CUSTOMER_ID). Se usa para
# demostrar que la API no valida a quién pertenece el recurso solicitado.
CUENTA_DE_OTRO_CLIENTE = 13899
CUSTOMER_ID_AJENO = 12545


class TestAutorizacionRota:
    """OWASP API1:2023 — Broken Object Level Authorization."""

    @pytest.mark.xfail(
        reason=(
            "Defecto confirmado: GET /accounts/{id} devuelve el detalle "
            "completo (incluido el saldo) de una cuenta que NO pertenece a "
            "VALID_CUSTOMER_ID, sin exigir ningún token ni cookie de sesión. "
            "Verificado también con curl antes de escribir este test."
        ),
        strict=True,
    )
    def test_tc_api_sec_001_acceso_a_cuenta_ajena_sin_autenticacion(self, api_client):
        """
        TC-API-SEC-001 — Acceso a cuenta ajena sin autenticación.

        Objetivo ISTQB: un cliente no debería poder consultar el detalle
        (incluido el saldo) de una cuenta que no le pertenece con solo
        conocer su ID numérico, y mucho menos sin autenticarse.
        """
        response = api_client.get_account(CUENTA_DE_OTRO_CLIENTE)
        cuerpo = api_client.body(response)

        es_cuenta_de_otro_cliente = (
            response.status_code == 200
            and isinstance(cuerpo, dict)
            and cuerpo.get("customerId") != VALID_CUSTOMER_ID
        )
        assert not es_cuenta_de_otro_cliente, (
            f"La API expuso la cuenta {CUENTA_DE_OTRO_CLIENTE} —perteneciente "
            f"al cliente {cuerpo.get('customerId') if isinstance(cuerpo, dict) else '?'}— "
            "sin verificar que el solicitante fuera su dueño."
        )

    @pytest.mark.xfail(
        reason=(
            "Defecto confirmado: POST /transfer ejecuta una transferencia de "
            "fondos real sin exigir login previo ni ningún header de "
            "autenticación. Verificado con curl: HTTP 200 y el dinero "
            "efectivamente se movió."
        ),
        strict=True,
    )
    def test_tc_api_sec_002_transferencia_sin_autenticacion(self, api_client):
        """
        TC-API-SEC-002 — Transferencia de fondos sin autenticación.

        Objetivo ISTQB: la operación más sensible del negocio (mover dinero)
        no debería ejecutarse nunca sin una identidad autenticada detrás.

        Nota: se transfiere de la cuenta hacia sí misma (mismo from/to) para
        que, aun si el defecto se corrigiera algún día y esto empezara a
        fallar como falla esperada, la ejecución del test no tenga efecto
        neto sobre el saldo real de la cuenta usada.
        """
        response = api_client.transfer(
            from_account_id=CUENTA_DE_OTRO_CLIENTE,
            to_account_id=CUENTA_DE_OTRO_CLIENTE,
            amount=1,
        )
        assert response.status_code != 200, (
            "La API ejecutó una transferencia de fondos sin ninguna "
            "credencial de autenticación en la petición."
        )

    @pytest.mark.xfail(
        reason=(
            "Defecto confirmado: POST /createAccount abre una cuenta nueva "
            "para CUALQUIER customerId sin autenticación, permitiendo asociar "
            "recursos nuevos a la cuenta de un tercero. Verificado con curl: "
            "HTTP 200 y la cuenta quedó creada."
        ),
        strict=True,
    )
    def test_tc_api_sec_003_creacion_de_cuenta_para_cliente_ajeno(self, api_client):
        """
        TC-API-SEC-003 — Creación de cuenta a nombre de un cliente ajeno.

        Objetivo ISTQB: solo el propio cliente (autenticado) debería poder
        abrir cuentas nuevas asociadas a su ID; la API no debería aceptar un
        customerId arbitrario en la petición sin validar quién la hace.

        Nota de efecto colateral: al ser un defecto real y no simulado, este
        test SÍ crea una cuenta nueva en la base demo compartida cada vez que
        corre —es el mismo tipo de efecto que miles de personas generan a
        diario practicando en este entorno público—.
        """
        response = api_client.create_account(
            customer_id=CUSTOMER_ID_AJENO,
            new_account_type=0,
            from_account_id=CUENTA_DE_OTRO_CLIENTE,
        )
        assert response.status_code != 200, (
            f"La API creó una cuenta nueva para el customerId "
            f"{CUSTOMER_ID_AJENO} sin exigir autenticación."
        )
