"""
Cliente HTTP base para la API REST de ParaBank.

Equivalente, en testing de API, a lo que BasePage es para testing de UI:
centraliza los detalles de bajo nivel (armar la URL completa, aplicar
timeout, registrar la última petición/respuesta) para que el cliente
concreto (ParaBankApiClient) solo tenga que declarar qué endpoint llama.
"""

import requests

from config import API_BASE_URL, DEFAULT_TIMEOUT


class BaseClient:
    def __init__(self, session=None):
        self.session = session or requests.Session()
        self.session.headers.update({"Accept": "application/json"})

        # Guardan la última petición/respuesta para que api_tests/conftest.py
        # pueda volcarlas a un archivo de evidencia si el test falla —el
        # equivalente, en testing de API, al screenshot de los tests de UI.
        self.last_request = None
        self.last_response = None

    def get(self, path, **kwargs):
        return self._request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self._request("POST", path, **kwargs)

    def _request(self, method, path, **kwargs):
        url = f"{API_BASE_URL}{path}"
        kwargs.setdefault("timeout", DEFAULT_TIMEOUT)

        response = self.session.request(method, url, **kwargs)

        self.last_request = {"method": method, "url": url, "kwargs": kwargs}
        self.last_response = response
        return response

    @staticmethod
    def body(response):
        """
        Devuelve el cuerpo de la respuesta ya parseado.

        ParaBank responde JSON en el camino feliz, pero texto plano (ej.
        "Could not find account #123") en los errores —confirmado inspeccionando
        las respuestas reales antes de escribir esto, no es una suposición—.
        Llamar a response.json() directamente sobre una respuesta de error
        lanzaría una excepción que no tiene nada que ver con lo que el test
        está verificando; este método centraliza el fallback en un solo
        lugar en vez de repetir un try/except en cada test.
        """
        try:
            return response.json()
        except ValueError:
            return response.text
