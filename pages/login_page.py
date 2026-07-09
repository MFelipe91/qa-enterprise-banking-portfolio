"""
Page Object de las pantallas de login y logout de ParaBank.

El formulario de login vive en la página de inicio (index.htm) dentro de un
panel lateral, por lo que LoginPage también actúa como punto de entrada para
navegar al sitio.

Nota de verificación: los locators de este archivo fueron confirmados
inspeccionando el HTML real que sirve la aplicación (no son suposiciones
genéricas), lo cual es especialmente relevante para el mensaje de error de
login, cuyo texto exacto se usa como oráculo en los tests de seguridad.
"""

from selenium.webdriver.common.by import By

from pages.base_page import BasePage
from config import BASE_URL


class LoginPage(BasePage):
    # Los campos de login de ParaBank NO tienen atributo id, solo name.
    USERNAME_INPUT = (By.NAME, "username")
    PASSWORD_INPUT = (By.NAME, "password")
    LOGIN_BUTTON = (By.CSS_SELECTOR, "input.button[value='Log In']")
    LOGOUT_LINK = (By.CSS_SELECTOR, "a[href='logout.htm']")

    # Mensaje de error genérico que ParaBank muestra ante credenciales
    # inválidas. Vive dentro de #rightPanel para no confundirlo con otros
    # <p class="error"> que puedan aparecer en pantallas distintas al login.
    ERROR_MESSAGE = (By.CSS_SELECTOR, "#rightPanel p.error")

    def open(self):
        """Navega a la página de inicio, donde se ubica el formulario de login."""
        self.driver.get(f"{BASE_URL}/index.htm")
        return self

    def login(self, username, password):
        """Completa el formulario de login y lo envía."""
        self.type(self.USERNAME_INPUT, username)
        self.type(self.PASSWORD_INPUT, password)
        self.click(self.LOGIN_BUTTON)
        return self

    def logout(self):
        """Cierra la sesión activa usando el link 'Log Out' del panel izquierdo."""
        self.click(self.LOGOUT_LINK)
        return self

    def get_error_message(self):
        """
        Retorna el texto del mensaje de error de login, o None si no aparece.

        Usa find_optional porque en el camino feliz (login válido) este
        mensaje NO debe existir, y verificar eso es justamente el objetivo de
        algunos tests: no tiene sentido que fallen por un TimeoutException
        cuando "no encontrar el error" es el resultado correcto.
        """
        element = self.find_optional(self.ERROR_MESSAGE, timeout=4)
        return element.text if element else None

    def is_logged_in(self):
        """
        Determina si hay una sesión activa comprobando la presencia del link
        de logout, que solo se renderiza en el panel izquierdo tras
        autenticarse correctamente.
        """
        return self.find_optional(self.LOGOUT_LINK, timeout=4) is not None
