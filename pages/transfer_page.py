"""
Page Object de "Accounts Overview" (para leer saldos) y "Transfer Funds".

Ambas pantallas cargan sus datos dinámicamente vía llamadas AJAX del lado del
cliente: se confirmó inspeccionando el HTML servido por la app que la tabla
de cuentas (#accountTable) y los <select> de origen/destino llegan VACÍOS en
el HTML inicial y se rellenan luego con JavaScript al recibir la respuesta de
"services_proxy/bank/...". Por eso ningún método de esta clase asume que un
contenedor visible ya tiene contenido: además de find()/find_optional() de
BasePage, se agregan esperas explícitas sobre las FILAS/OPCIONES en sí.
"""

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select

from pages.base_page import BasePage
from config import BASE_URL


class TransferPage(BasePage):
    ACCOUNT_TABLE_ROWS = (By.CSS_SELECTOR, "#accountTable tbody tr")
    AMOUNT_INPUT = (By.ID, "amount")
    FROM_ACCOUNT_SELECT = (By.ID, "fromAccountId")
    TO_ACCOUNT_SELECT = (By.ID, "toAccountId")
    FROM_ACCOUNT_OPTIONS = (By.CSS_SELECTOR, "#fromAccountId option")
    TRANSFER_BUTTON = (By.CSS_SELECTOR, "input.button[value='Transfer']")
    RESULT_PANEL = (By.ID, "showResult")
    ERROR_PANEL = (By.ID, "showError")

    def open_overview(self):
        """Navega a 'Accounts Overview' (requiere sesión activa) y espera a
        que la tabla de cuentas termine de poblarse vía AJAX."""
        self.driver.get(f"{BASE_URL}/overview.htm")
        self.wait.until(
            EC.presence_of_all_elements_located(self.ACCOUNT_TABLE_ROWS)
        )
        return self

    def open_transfer(self):
        """Navega a 'Transfer Funds' (requiere sesión activa) y espera a que
        el <select> de cuenta origen tenga al menos una opción cargada.

        Sin esta espera, un Select() inmediato encontraría 0 opciones
        —porque el <select> llega vacío en el HTML— y fallaría con un error
        que no tiene nada que ver con el escenario que se está probando.
        """
        self.driver.get(f"{BASE_URL}/transfer.htm")
        self.wait.until(
            lambda d: len(d.find_elements(*self.FROM_ACCOUNT_OPTIONS)) > 0
        )
        return self

    def get_account_balance(self, account_id):
        """Lee el saldo (columna 'Balance') de una cuenta específica desde la
        tabla de Accounts Overview y lo retorna como float."""
        rows = self.wait.until(
            EC.presence_of_all_elements_located(self.ACCOUNT_TABLE_ROWS)
        )
        for row in rows:
            cells = row.find_elements(By.TAG_NAME, "td")
            if cells and cells[0].text.strip() == str(account_id):
                return self._parse_currency(cells[1].text)
        raise ValueError(
            f"No se encontró la cuenta {account_id} en Accounts Overview."
        )

    def get_first_two_account_ids(self):
        """Retorna los IDs de las dos primeras cuentas del usuario logueado,
        leídos directamente de las filas de la tabla —fuente única de verdad
        sobre qué cuentas existen— para poder transferir entre cuentas
        propias sin depender de IDs hardcodeados que podrían no pertenecer
        al usuario configurado en config.py."""
        rows = self.wait.until(
            EC.presence_of_all_elements_located(self.ACCOUNT_TABLE_ROWS)
        )
        account_ids = []
        for row in rows:
            cells = row.find_elements(By.TAG_NAME, "td")
            if cells and cells[0].text.strip().isdigit():
                account_ids.append(cells[0].text.strip())
            if len(account_ids) == 2:
                break
        if len(account_ids) < 2:
            raise ValueError(
                "El usuario de prueba necesita al menos 2 cuentas propias "
                "para probar transferencias entre cuentas."
            )
        return account_ids[0], account_ids[1]

    def transfer(self, amount, from_account_id, to_account_id):
        """Completa y envía el formulario de transferencia de fondos."""
        self.type(self.AMOUNT_INPUT, str(amount))
        Select(self.find(self.FROM_ACCOUNT_SELECT)).select_by_value(str(from_account_id))
        Select(self.find(self.TO_ACCOUNT_SELECT)).select_by_value(str(to_account_id))
        self.click(self.TRANSFER_BUTTON)
        return self

    def is_transfer_successful(self):
        """Confirma éxito verificando la aparición del panel #showResult.

        Usa find_optional: en el escenario negativo (monto inválido) este
        panel NO debe aparecer —en su lugar aparece #showError—, y verificar
        su ausencia es justamente el objetivo del test, no un error del
        framework.
        """
        return self.find_optional(self.RESULT_PANEL, timeout=5) is not None

    @staticmethod
    def _parse_currency(text):
        """Convierte un texto con formato '$1,234.56' al float 1234.56."""
        return float(text.replace("$", "").replace(",", "").strip())
