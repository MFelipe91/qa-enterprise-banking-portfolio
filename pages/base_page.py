"""
Clase base para todos los Page Objects del framework.

Encapsula las esperas explícitas (WebDriverWait) para evitar dos problemas
clásicos de la automatización con Selenium:

  1. Sleeps fijos (time.sleep) que hacen la suite lenta e igual de frágil.
  2. Fallos intermitentes por contenido cargado vía AJAX —muy presente en
     ParaBank, donde la tabla de cuentas y los <select> de transferencia
     llegan VACÍOS en el HTML inicial y se rellenan luego con JavaScript—.

Todo Page Object concreto debe heredar de BasePage y usar estos wrappers en
lugar de llamar a driver.find_element directamente.
"""

from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

from config import DEFAULT_TIMEOUT


class BasePage:
    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, DEFAULT_TIMEOUT)

    def find(self, locator, timeout=DEFAULT_TIMEOUT):
        """
        Espera a que el elemento sea VISIBLE y lo retorna.

        Lanza TimeoutException con un mensaje descriptivo —incluye el locator
        y la URL actual— si el elemento no aparece a tiempo, para que el
        reporte de pytest señale exactamente qué elemento faltó y en qué
        pantalla, sin tener que abrir el traceback completo de Selenium.
        """
        try:
            return WebDriverWait(self.driver, timeout).until(
                EC.visibility_of_element_located(locator)
            )
        except TimeoutException:
            raise TimeoutException(
                f"No se encontró (o no fue visible) el elemento con locator "
                f"{locator} tras esperar {timeout}s. URL actual: "
                f"{self.driver.current_url}"
            )

    def find_optional(self, locator, timeout=3):
        """
        Igual que find(), pero retorna None en vez de lanzar una excepción
        cuando el elemento no aparece dentro del timeout.

        Necesario para tests donde "no encontrar algo" ES el resultado
        esperado (ej: verificar que un mensaje de error NO aparece tras un
        login válido). Usar find() en ese escenario forzaría a esperar el
        timeout completo y además rompería el test con una excepción que no
        tiene relación con el aserto real que se quiere hacer.
        """
        try:
            return WebDriverWait(self.driver, timeout).until(
                EC.visibility_of_element_located(locator)
            )
        except TimeoutException:
            return None

    def click(self, locator, timeout=DEFAULT_TIMEOUT):
        """
        Espera a que el elemento sea CLICKEABLE (visible y habilitado), no
        solo visible. Un elemento puede ser visible pero seguir deshabilitado
        mientras carga una animación o queda cubierto por un overlay; hacer
        click() sin esta espera es una causa clásica de tests intermitentes.
        """
        try:
            element = WebDriverWait(self.driver, timeout).until(
                EC.element_to_be_clickable(locator)
            )
        except TimeoutException:
            raise TimeoutException(
                f"El elemento con locator {locator} no fue clickeable tras "
                f"esperar {timeout}s. URL actual: {self.driver.current_url}"
            )
        element.click()
        return element

    def type(self, locator, text, timeout=DEFAULT_TIMEOUT):
        """
        Limpia el campo (.clear()) antes de escribir. Sin este paso,
        send_keys() concatena el texto nuevo al valor que ya tuviera el
        input —por ejemplo un valor precargado por el navegador o dejado por
        un test anterior—, produciendo datos de prueba corruptos de forma
        silenciosa.
        """
        element = self.find(locator, timeout)
        element.clear()
        element.send_keys(text)
        return element
