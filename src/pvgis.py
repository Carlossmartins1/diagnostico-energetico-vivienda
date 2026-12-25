"""Descarga de PVGIS (Comisión Europea) la producción fotovoltaica horaria de un año tipo.

Uso:
    python src/pvgis.py

Guarda data/precios/pvgis_<escenario>.csv con la producción en kWh por hora (año 2023)
para cada escenario de SUPUESTOS. Ubicación: coordenadas genéricas del centro de Madrid.
"""
from pathlib import Path

import pandas as pd
import requests

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "data" / "precios"
URL = "https://re.jrc.ec.europa.eu/api/v5_3/seriescalc"
LAT, LON = 40.4168, -3.7038  # centro de Madrid (genérico, no es la vivienda)
ANIO = 2023

# kWp, inclinación (0 = horizontal, 90 = vertical), orientación (0 = sur, -90 = este, 90 = oeste)
ESCENARIOS = {
    "balcon_sur": (0.8, 90, 0),
    "balcon_oeste": (0.8, 90, 90),
    "tejado_sur": (1.5, 30, 0),
}


def descargar(kwp, inclinacion, orientacion):
    r = requests.get(URL, timeout=60, params={
        "lat": LAT, "lon": LON, "peakpower": kwp, "loss": 14, "angle": inclinacion, "aspect": orientacion,
        "pvcalculation": 1, "startyear": ANIO, "endyear": ANIO, "outputformat": "json",
    })
    r.raise_for_status()
    horas = pd.DataFrame(r.json()["outputs"]["hourly"])
    # "time" viene en UTC con formato 20230101:0010 (el minuto indica el centro del intervalo)
    t = pd.to_datetime(horas["time"].str.slice(0, 11), format="%Y%m%d:%H", utc=True).dt.tz_convert("Europe/Madrid")
    return pd.DataFrame({"hora_local": t, "kwh": horas["P"] / 1000})


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    for nombre, (kwp, inc, ori) in ESCENARIOS.items():
        serie = descargar(kwp, inc, ori)
        serie.to_csv(SALIDA / f"pvgis_{nombre}.csv", index=False)
        print(f"{nombre}: {kwp} kWp, {inc}°, orientación {ori}° → {serie.kwh.sum():.0f} kWh/año "
              f"({serie.kwh.sum() / kwp:.0f} kWh/kWp)")


if __name__ == "__main__":
    main()
