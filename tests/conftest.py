"""
Fixtures compartidas de los tests de UI (Selenium).

Vive DENTRO de tests/ —y no en la raíz del repo— a propósito: un conftest.py
en la raíz aplicaría a todo el árbol de tests, incluyendo api_tests/, y
forzaría a los tests de API (que no usan navegador) a levantar una instancia
de Chrome solo para satisfacer el fixture `driver` del que dependen. Pytest
resuelve fixtures por cercanía: un conftest.py dentro de tests/ solo aplica a
los tests que viven ahí.

El fixture `driver` centraliza el ciclo de vida completo (setup/teardown) del
WebDriver para que ningún test tenga que instanciar ni cerrar el navegador
manualmente. Al usar `yield`, el bloque posterior se ejecuta SIEMPRE al
finalizar el test —incluso si este falla o lanza una excepción— evitando
procesos de Chrome huérfanos que degradarían ejecuciones futuras en CI.
"""

import os

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

from config import HEADLESS

SCREENSHOTS_DIR = "screenshots"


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


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """
    Pytest solo sabe si un test pasó o falló DESPUÉS de que ya terminó —para
    entonces el fixture `driver` ya hizo su teardown y cerró el navegador—.
    Este hook intercepta el resultado de cada fase (setup/call/teardown) y lo
    guarda en el propio `item` (ej. `item.rep_call`), para que el fixture de
    abajo pueda consultarlo mientras el navegador SIGUE abierto.
    """
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)


@pytest.fixture(autouse=True)
def capturar_screenshot_en_fallo(request, driver):
    """
    Guarda un screenshot del navegador en el momento exacto de un fallo
    INESPERADO (no aplica a los `xfail` documentados, como TC-FUNC-002: esos
    ya están explicados en el código, no necesitan evidencia visual extra).

    Es autouse porque su valor es justamente no requerir que cada test lo
    pida explícitamente: cualquier test nuevo que se agregue a esta carpeta
    queda con esta protección automáticamente.

    IMPORTANTE: este fixture debe recibir `driver` como parámetro (aunque no
    se use directamente en el setup) para forzar el orden correcto de
    teardown. Pytest finaliza los fixtures en orden inverso al de su
    creación; al declarar esta dependencia, Pytest garantiza que el bloque
    posterior al `yield` corre ANTES de que `driver` haga su propio teardown
    (chrome_driver.quit()). Sin esta dependencia explícita, el navegador ya
    está cerrado cuando se intenta capturar la screenshot y save_screenshot()
    falla con un error de conexión.
    """
    yield

    resultado = getattr(request.node, "rep_call", None)
    if resultado is None or not resultado.failed:
        return

    os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
    nombre_archivo = request.node.name.replace("/", "_").replace("::", "__") + ".png"
    ruta = os.path.join(SCREENSHOTS_DIR, nombre_archivo)
    driver.save_screenshot(ruta)
    print(f"\n[screenshot] Fallo capturado en: {ruta}")
