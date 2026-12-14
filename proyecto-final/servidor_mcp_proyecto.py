# Servidor MCP con las herramientas de la planta de flotación, para la sección 5 del cuaderno
# Proyecto_final_ALUMNO.ipynb. Es una copia, renombrada, de servidor_mcp_planta_DEMO.py (Semana 7):
# carga modelos_planta_proyecto.joblib, copia de modelos_planta_DEMO.joblib.
#
# Cada herramienta es una función de Python; su descripción, la que lee el modelo, es su
# docstring (el texto entre comillas triples bajo el def). El cuaderno arranca este programa y
# le habla por su entrada y su salida estándar: por eso aquí no se usa print.

from pathlib import Path

import joblib
import pandas as pd
from mcp.server import MCPServer

carpeta_servidor = Path(__file__).parent
ruta_modelos = carpeta_servidor / 'modelos_planta_proyecto.joblib'
if not ruta_modelos.exists():
    raise FileNotFoundError('Falta modelos_planta_proyecto.joblib en esta carpeta')

modelos_planta = joblib.load(ruta_modelos)
if 'consignas' not in modelos_planta:
    raise KeyError('modelos_planta_proyecto.joblib no tiene el rango de las consignas')
variables_proceso = modelos_planta['variables_proceso']
escalador = modelos_planta['escalador']
regresion = modelos_planta['regresion']
consignas = modelos_planta['consignas']
percentil_10 = modelos_planta['percentil_10']
percentil_90 = modelos_planta['percentil_90']


# "iron_feed: float" dice que el argumento es un número, y "-> str", que la función devuelve un texto.

def estimar_silice(iron_feed: float, silica_feed: float, almidon_medio: float, amina_media: float,
                   caudal_pulpa: float, ph_medio: float, densidad: float, aire_medio: float,
                   nivel_medio: float) -> str:
    """Estima el % de sílice del concentrado con las lecturas de las 9 variables de proceso
    (regresión lineal; error medio de unos 0,6 puntos)."""
    fila = {
        'iron_feed': iron_feed,
        'silica_feed': silica_feed,
        'almidon_medio': almidon_medio,
        'amina_media': amina_media,
        'caudal_pulpa': caudal_pulpa,
        'ph_medio': ph_medio,
        'densidad': densidad,
        'aire_medio': aire_medio,
        'nivel_medio': nivel_medio,
    }
    lecturas = pd.DataFrame([fila])
    lecturas_ordenadas = lecturas[variables_proceso]   # las columnas, en el orden del modelo
    X_lecturas = escalador.transform(lecturas_ordenadas)
    estimacion = regresion.predict(X_lecturas)
    silice_estimada = estimacion[0]
    return f'Sílice estimada: {silice_estimada:.2f} %. Límite de especificación: 3 %.'


def efecto_consignas() -> str:
    """Dice cuánto cambia la sílice estimada por cada unidad que sube cada consigna que puede ajustar
    el operador (amina_media, almidon_medio y aire_medio), y el rango habitual de cada una."""
    lineas = []
    for consigna in consignas:
        posicion = variables_proceso.index(consigna)
        # La regresión usa las variables estandarizadas: al dividir el coeficiente por la
        # desviación típica sale la pendiente por cada unidad de la consigna.
        pendiente = regresion.coef_[posicion] / escalador.scale_[posicion]
        if pendiente < 0:
            sentido = 'baja'
        else:
            sentido = 'sube'
        tamano = abs(pendiente)
        bajo = percentil_10[consigna]
        alto = percentil_90[consigna]
        linea = (f'{consigna}: por cada unidad que sube, la sílice estimada {sentido} {tamano:.5f} puntos. '
                 f'Rango habitual: {bajo:.0f} a {alto:.0f}.')
        lineas.append(linea)
    return '\n'.join(lineas)


servidor = MCPServer('planta-flotacion', log_level='WARNING')
servidor.add_tool(estimar_silice)
servidor.add_tool(efecto_consignas)

if __name__ == '__main__':
    servidor.run(transport='stdio')
