"""
Fixtures de los tests de API.

A diferencia de tests/conftest.py (que crea un navegador Chrome completo),
acá basta con un cliente HTTP liviano: los tests de API corren en segundos,
no en minutos, porque no hay renderizado de página ni esperas de UI de por
medio. Esa diferencia de velocidad es, en sí misma, una de las razones por
las que una suite de API complementa —y no reemplaza— una suite de UI.
"""

import json
import os

import pytest

from api_tests.clients.parabank_api_client import ParaBankApiClient

EVIDENCE_DIR = os.path.join("api_tests", "evidence")


@pytest.fixture
def api_client():
    client = ParaBankApiClient()
    yield client
    client.session.close()


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Ver el mismo hook en tests/conftest.py: intercepta el resultado de
    cada test para que el fixture de evidencia sepa si falló."""
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)


@pytest.fixture(autouse=True)
def capturar_evidencia_en_fallo(request, api_client):
    """
    Equivalente, en testing de API, al screenshot de tests/conftest.py: en
    vez de una imagen, la evidencia útil de un fallo de API es la última
    petición y respuesta HTTP —exactamente lo que alguien necesita para
    reproducir el bug: método, URL, parámetros, y qué respondió el servidor—.

    A diferencia del fixture de screenshot, acá no hace falta forzar el
    orden de teardown: `last_response` ya quedó guardado en memoria en el
    momento en que se hizo la petición, y cerrar la sesión HTTP después no
    borra esos datos (a diferencia de cerrar un proceso de navegador, que si
    impide tomar una screenshot nueva).
    """
    yield

    resultado = getattr(request.node, "rep_call", None)
    if resultado is None or not resultado.failed:
        return

    if api_client.last_response is None:
        return

    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    nombre_archivo = request.node.name.replace("/", "_").replace("::", "__") + ".json"
    ruta = os.path.join(EVIDENCE_DIR, nombre_archivo)

    response = api_client.last_response
    evidencia = {
        "request": {
            "method": api_client.last_request["method"],
            "url": api_client.last_request["url"],
            "params": api_client.last_request["kwargs"].get("params"),
        },
        "response": {
            "status_code": response.status_code,
            "body": api_client.body(response),
        },
    }
    with open(ruta, "w", encoding="utf-8") as archivo:
        json.dump(evidencia, archivo, indent=2, ensure_ascii=False)

    print(f"\n[evidencia] Fallo capturado en: {ruta}")
