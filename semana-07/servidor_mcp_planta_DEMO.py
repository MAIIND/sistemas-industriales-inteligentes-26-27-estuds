# Servidor MCP con las herramientas de la planta de flotación (Semana 7).
# Lo usa el cuaderno de demostración, Semana7_agente_DEMO.ipynb.
#
# Carga el modelo que guarda Semana7_modelos_planta_DEMO.ipynb (modelos_planta_DEMO.joblib) y la
# tabla horaria, y ofrece las herramientas al agente. Cada herramienta es una función de
# Python; su descripción, la que lee el modelo, es su docstring (el texto entre comillas
# triples bajo el def).
#
# Lo arranca el cliente MCP (en el cuaderno, la sección 3) como otro programa y le habla
# por su entrada y su salida estándar (transporte stdio). Por eso este programa no debe
# imprimir nada con print: su salida estándar es el canal del protocolo.
#
# Cualquier otro cliente MCP (VS Code, Claude Desktop...) puede usarlo igual, lanzando
# con el Python del entorno del curso:
#     python servidor_mcp_planta_DEMO.py

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from mcp.server import MCPServer

# --- Datos y modelos ---

carpeta_servidor = Path(__file__).parent
ruta_tabla = carpeta_servidor / '..' / 'datasets' / 'flotacion_semisintetica_horaria.csv'
ruta_modelos = carpeta_servidor / 'modelos_planta_DEMO.joblib'
if not ruta_modelos.exists():
    raise FileNotFoundError('Falta modelos_planta_DEMO.joblib: ejecuta antes Semana7_modelos_planta_DEMO.ipynb')

tabla = pd.read_csv(ruta_tabla, parse_dates=['date'])
modelos_planta = joblib.load(ruta_modelos)
variables_proceso = modelos_planta['variables_proceso']
escalador = modelos_planta['escalador']
regresion = modelos_planta['regresion']
silice_media_train = modelos_planta['silice_media_train']
valor_medio = modelos_planta['valor_medio']
percentil_10 = modelos_planta['percentil_10']
percentil_90 = modelos_planta['percentil_90']
centro_normal = modelos_planta['centro_normal']
covarianza_inversa = modelos_planta['covarianza_inversa']
limite_anomalia = modelos_planta['limite_anomalia']

ERROR_HORA = {'error': 'No hay datos de esa hora. Usa el formato AAAA-MM-DD HH:MM, por ejemplo 2017-04-21 06:00.'}


def leer_hora(hora):
    # Devuelve las 9 variables de proceso de esa hora (una fila), o None si no hay datos.
    try:
        instante = pd.Timestamp(hora)
    except ValueError:
        return None
    filas = tabla[tabla['date'] == instante]
    if len(filas) == 0:
        return None
    return filas[variables_proceso]


def distancia_mahalanobis(lecturas):
    # Distancia de Mahalanobis (al cuadrado) de cada fila al centro de la operación normal.
    diferencias = lecturas.to_numpy() - centro_normal
    productos = diferencias @ covarianza_inversa
    return np.sum(productos * diferencias, axis=1)


# --- Las herramientas ---
# "hora: str" dice que el argumento es un texto, y "-> dict", que la función devuelve un
# diccionario. Con el nombre, el docstring y el tipo del argumento, el servidor construye
# la descripción que lee el modelo.

def hora_anomala(hora: str) -> dict:
    """Comprueba si las variables de proceso de una hora se parecen a la operación normal de la
    planta. Si la hora es anómala, las estimaciones de los modelos no son fiables. La hora va con el
    formato AAAA-MM-DD HH:MM."""
    lecturas = leer_hora(hora)
    if lecturas is None:
        return ERROR_HORA
    distancias = distancia_mahalanobis(lecturas)
    distancia = float(distancias[0])
    anomala = bool(distancia > limite_anomalia)
    return {'hora': hora, 'anomala': anomala,
            'distancia': round(distancia, 1), 'limite': round(limite_anomalia, 1)}


def estimar_silice(hora: str) -> dict:
    """Estima el % de sílice del concentrado en una hora a partir de las variables de proceso de esa
    hora (regresión lineal; error medio de unos 0,6 puntos). La hora va con el formato AAAA-MM-DD HH:MM."""
    lecturas = leer_hora(hora)
    if lecturas is None:
        return ERROR_HORA
    X_hora = escalador.transform(lecturas)
    estimacion = regresion.predict(X_hora)
    silice_estimada = float(estimacion[0])
    return {'hora': hora, 'silice_estimada': round(silice_estimada, 2), 'limite_especificacion': 3.0}


def contribuciones(hora: str) -> dict:
    """Explica la estimación de la sílice de una hora: para cada variable de proceso da su valor, su
    valor medio, su rango habitual y su contribución, los puntos de sílice que suma (+) o resta (-) a
    la sílice media. Ordenadas de mayor a menor efecto. La hora va con el formato AAAA-MM-DD HH:MM."""
    lecturas = leer_hora(hora)
    if lecturas is None:
        return ERROR_HORA
    X_hora = escalador.transform(lecturas)
    aportes = regresion.coef_ * X_hora[0]
    tamano_aportes = np.abs(aportes)
    orden = np.argsort(-tamano_aportes)   # de mayor a menor efecto
    lista_variables = []
    for posicion in orden:
        nombre = variables_proceso[posicion]
        valor = float(lecturas[nombre].iloc[0])
        aporte = float(aportes[posicion])
        lista_variables.append({
            'variable': nombre,
            'valor': round(valor, 1),
            'valor_medio': float(valor_medio[nombre]),
            'rango_habitual': [float(percentil_10[nombre]), float(percentil_90[nombre])],
            'contribucion': round(aporte, 2),
        })
    return {'hora': hora, 'silice_media': round(silice_media_train, 2), 'variables': lista_variables}


# --- El servidor ---

servidor = MCPServer('planta-flotacion', log_level='WARNING')
servidor.add_tool(hora_anomala)
servidor.add_tool(estimar_silice)
servidor.add_tool(contribuciones)

if __name__ == '__main__':
    servidor.run(transport='stdio')
