"""
Fixtures compartidas de Pytest.

El fixture `driver` centraliza el ciclo de vida completo (setup/teardown) del
WebDriver para que ningún test tenga que instanciar ni cerrar el navegador
manualmente. Al usar `yield`, el bloque posterior se ejecuta SIEMPRE al
finalizar el test —incluso si este falla o lanza una excepción— evitando
procesos de Chrome huérfanos que degradarían ejecuciones futuras en CI.
"""

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

from config import HEADLESS


@pytest.fixture
def driver():
    """
    Setup: crea una instancia de Chrome WebDriver.
    Teardown: cierra el navegador y libera el proceso al terminar el test.
    """
    options = Options()
    if HEADLESS:
        # "--headless=new" usa el motor headless moderno de Chrome, con
        # renderizado más fiel al modo con interfaz que el headless clásico.
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")

    chrome_driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options,
    )

    # Esperas implícitas desactivadas a propósito: todas las esperas del
    # framework son explícitas y viven en BasePage (find/find_optional/click).
    # Mezclar esperas implícitas y explícitas es una causa conocida de
    # timeouts impredecibles en Selenium.
    chrome_driver.implicitly_wait(0)

    yield chrome_driver

    chrome_driver.quit()
