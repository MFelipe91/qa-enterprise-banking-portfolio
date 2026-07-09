"""
Cliente de la API REST de ParaBank.

A diferencia de los Page Objects de UI —que se separan uno por pantalla—
acá se agrupan TODOS los endpoints en una sola clase: no hay "pantallas"
distintas, es una API plana de un puñado de recursos relacionados (login,
cuentas, transferencias) que ningún test de esta suite necesita mezclar con
clientes de otro dominio. Separarla en más clases solo agregaría fixtures y
complejidad sin un beneficio real.

Todos los endpoints fueron verificados con curl antes de escribir este
cliente (ver historial de la conversación): no son rutas supuestas.
"""

from api_tests.clients.base_client import BaseClient


class ParaBankApiClient(BaseClient):
    def login(self, username, password):
        """GET /login/{username}/{password} -> datos del customer autenticado."""
        return self.get(f"/login/{username}/{password}")

    def get_accounts(self, customer_id):
        """GET /customers/{customer_id}/accounts -> cuentas de un cliente."""
        return self.get(f"/customers/{customer_id}/accounts")

    def get_account(self, account_id):
        """GET /accounts/{account_id} -> detalle de una cuenta puntual."""
        return self.get(f"/accounts/{account_id}")

    def get_transactions(self, account_id):
        """GET /accounts/{account_id}/transactions -> historial de movimientos."""
        return self.get(f"/accounts/{account_id}/transactions")

    def transfer(self, from_account_id, to_account_id, amount):
        """POST /transfer -> ejecuta una transferencia de fondos."""
        return self.post(
            "/transfer",
            params={
                "fromAccountId": from_account_id,
                "toAccountId": to_account_id,
                "amount": amount,
            },
        )

    def create_account(self, customer_id, new_account_type, from_account_id):
        """POST /createAccount -> abre una cuenta nueva para un cliente."""
        return self.post(
            "/createAccount",
            params={
                "customerId": customer_id,
                "newAccountType": new_account_type,
                "fromAccountId": from_account_id,
            },
        )
