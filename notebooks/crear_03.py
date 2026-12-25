"""Genera notebooks/03_tarifas.ipynb (se ejecuta después con nbconvert)."""
from pathlib import Path

import nbformat as nbf

nb = nbf.v4.new_notebook()
md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell

nb.cells = [
    md("""# 03 · Tarifas

**Preguntas que responde este notebook**
1. ¿Cómo funciona mi tarifa indexada y cuánto margen me cobra la comercializadora sobre el mercado?
2. ¿Cuánto habría pagado con el PVPC (la tarifa regulada de luz) con mi consumo hora a hora?
3. ¿A partir de qué precio me compensa una tarifa fija?
4. ¿Cuánto ahorraría pasando el gas a la TUR (tarifa regulada de gas)?

**Datos:** curva horaria de Datadis, facturas procesadas y precios horarios de REE ESIOS (`src/precios_esios.py`): PVPC 2.0TD (indicador 1001) y mercado diario OMIE (indicador 600).

**Para comparar en igualdad de condiciones**, todos los escenarios usan el mismo periodo que las facturas de luz (30/01 – 20/11/2026) y los impuestos normales de hoy (impuesto eléctrico 5,11 % e IVA 21 %)."""),
    code("""import os
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

RAIZ = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
MODO = os.environ.get("DIAG_DATOS", "real_local")  # "real_local" o "sintetico"
DATOS = RAIZ / "data" / MODO
PRECIOS = RAIZ / "data" / "precios"
FIG = RAIZ / "informe" / ("figuras" if MODO == "real_local" else "figuras_sintetico")
FIG.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.3, "font.size": 10})
IEE, IVA = 0.0511, 0.21
P = ["P1", "P2", "P3"]

luz = pd.read_csv(DATOS / "procesado" / "facturas_luz.csv", parse_dates=["inicio", "fin"])
gas = pd.read_csv(DATOS / "procesado" / "facturas_gas.csv", parse_dates=["inicio", "fin"])

# Curva horaria (hora de inicio local) con periodos 2.0TD, igual que en el notebook 02
curva = pd.read_csv(next((DATOS / "datadis").glob("Consumo_*.csv")), sep=";", decimal=",")
curva = curva[["fecha", "hora", "consumo_kWh"]].rename(columns={"consumo_kWh": "kwh"})
curva["fecha"] = pd.to_datetime(curva["fecha"])
curva["hora"] = curva["hora"].str.slice(0, 2).astype(int) - 1
FESTIVOS = pd.to_datetime(["2026-01-01", "2026-01-06", "2026-05-01", "2026-08-15", "2026-10-12",
                           "2026-11-01", "2026-12-06", "2026-12-08", "2026-12-25"])
dow = curva.fecha.dt.day_of_week
curva["periodo"] = np.select(
    [(dow >= 5) | curva.fecha.isin(FESTIVOS) | (curva.hora < 8),
     curva.hora.between(10, 13) | curva.hora.between(18, 21)],
    ["P3", "P1"], default="P2")

# Precios horarios: los agrupo por fecha y hora local (en el cambio de hora de octubre hay dos horas "2")
def cargar_precio(nombre):
    s = pd.read_csv(PRECIOS / f"{nombre}.csv")
    t = pd.to_datetime(s["datetime_utc"], utc=True).dt.tz_convert("Europe/Madrid")
    s = pd.DataFrame({"fecha": pd.to_datetime(t.dt.date), "hora": t.dt.hour, nombre: s["eur_mwh"] / 1000})
    return s.groupby(["fecha", "hora"], as_index=False)[nombre].mean()

curva = curva.merge(cargar_precio("pvpc_2_0td"), on=["fecha", "hora"], how="left")
curva = curva.merge(cargar_precio("omie"), on=["fecha", "hora"], how="left")
print("Horas sin precio:", curva[["pvpc_2_0td", "omie"]].isna().sum().to_dict())

# Me quedo con el periodo cubierto por las facturas
curva = curva[(curva.fecha >= luz.inicio.min()) & (curva.fecha <= luz.fin.max())].copy()
DIAS = curva.fecha.nunique()
ANUAL = 365 / DIAS
print(f"Periodo comparado: {luz.inicio.min():%d/%m/%Y} – {luz.fin.max():%d/%m/%Y} ({DIAS} días, {curva.kwh.sum():.0f} kWh)")"""),

    md("""## 1. Cómo funciona mi tarifa indexada
En una tarifa indexada, el precio de la energía sigue al mercado mayorista (OMIE) más un margen de la comercializadora. Comparo, en cada factura, lo que me cobra la comercializadora por la energía con el precio OMIE medio de esas horas, ponderado por mi consumo. La diferencia es lo que añade la comercializadora (margen, desvíos, servicios de ajuste, garantías de origen…)."""),
    code("""filas = []
for _, f in luz.iterrows():
    tramo = curva[(curva.fecha >= f.inicio) & (curva.fecha <= f.fin)]
    omie = (tramo.kwh * tramo.omie).sum() / tramo.kwh.sum()
    actual = f[[f"importe_energia_{p}" for p in P]].sum() / f.kwh_total
    filas.append({"factura": f.fin.strftime("%b %y"), "omie_eur_kwh": omie, "comercializadora_eur_kwh": actual, "diferencia": actual - omie})
indexada = pd.DataFrame(filas)
print(indexada.round(3).to_string(index=False))

fig, ax = plt.subplots(figsize=(9, 3.8))
ax.plot(indexada.factura, indexada.omie_eur_kwh, "o-", label="OMIE (mercado mayorista), ponderado por mi consumo", color="#2a6f97")
ax.plot(indexada.factura, indexada.comercializadora_eur_kwh, "o-", label="Lo que me cobra la comercializadora", color="#f4a259")
ax.fill_between(indexada.factura, indexada.omie_eur_kwh, indexada.comercializadora_eur_kwh, color="#f4a259", alpha=0.15)
ax.set_ylabel("€/kWh"); ax.set_title("Tarifa indexada: precio de la comercializadora frente al mercado")
ax.legend(frameon=False)
plt.tight_layout(); plt.savefig(FIG / "03_indexada_vs_omie.png"); plt.show()
corr = indexada[["omie_eur_kwh", "comercializadora_eur_kwh"]].corr().iloc[0, 1]
print(f"\\nCorrelación entre OMIE y el precio de la comercializadora: {corr:.2f} · diferencia media: {indexada.diferencia.mean():.3f} €/kWh")"""),

    md("""## 2. Escenarios de luz
Calculo lo que habría pagado en el mismo periodo con:
- **Actual (indexada):** lo facturado, recalculado con los impuestos de hoy.
- **PVPC:** precio horario oficial de REE (energía + peajes + cargos) multiplicado por mi consumo de cada hora. El término de potencia es el regulado más el margen de comercialización del PVPC (3,113 €/kW·año, valor vigente según el RD 216/2014, que doy por supuesto).
- **Tarifa fija:** un precio único de energía para todas las horas, más los mismos peajes y cargos regulados. Pruebo varios precios para ver a partir de cuál compensa.

La potencia, el contador y los peajes y cargos son iguales en todos los escenarios (son regulados), salvo el margen del PVPC."""),
    code("""potencia = luz[["importe_potencia_P1", "importe_potencia_P2"]].sum().sum()
contador = luz["alquiler_contador"].sum()
peajes_cargos = luz[[f"importe_{b}_{p}" for b in ("peaje", "cargos") for p in P]].sum().sum()
energia_eni = luz[[f"importe_energia_{p}" for p in P]].sum().sum()
kw = luz["potencia_kw_P1"].iloc[-1]

def con_impuestos(base_electricidad, contador):
    return (base_electricidad * (1 + IEE) + contador) * (1 + IVA)

escenarios = {}
escenarios["Actual (indexada)"] = con_impuestos(potencia + peajes_cargos + energia_eni, contador)

pvpc_energia = (curva.kwh * curva.pvpc_2_0td).sum()           # incluye peajes y cargos
margen_pvpc = 3.113 * kw * DIAS / 365
escenarios["PVPC"] = con_impuestos(potencia + margen_pvpc + pvpc_energia, contador)

kwh = curva.kwh.sum()
for precio in (0.10, 0.12, 0.14):
    escenarios[f"Fija a {precio:.2f} €/kWh"] = con_impuestos(potencia + peajes_cargos + precio * kwh, contador)

# Precio fijo de energía que igualaría lo que he pagado con la indexada
precio_equilibrio = energia_eni / kwh

tabla = pd.DataFrame({"periodo (€)": escenarios}).round(0)
tabla["al año (€)"] = (tabla["periodo (€)"] * ANUAL).round(0)
tabla["ahorro al año (€)"] = (tabla.loc["Actual (indexada)", "al año (€)"] - tabla["al año (€)"]).round(0)
print(tabla.to_string())
print(f"\\nUna tarifa fija compensa si su precio de energía (sin peajes ni cargos) baja de {precio_equilibrio:.3f} €/kWh.")
print(f"Con el precio de la comercializadora de las últimas facturas ({indexada.comercializadora_eur_kwh.iloc[-2:].mean():.3f} €/kWh), el umbral para los próximos meses es más alto.")

fig, ax = plt.subplots(figsize=(8, 3.6))
colores = ["#bc4b51"] + ["#2a9d8f"] + ["#8d99ae"] * 3
ax.barh(tabla.index[::-1], tabla["al año (€)"][::-1], color=colores[::-1])
for i, v in enumerate(tabla["al año (€)"][::-1]):
    ax.text(v + 5, i, f"{v:.0f} €", va="center")
ax.set_xlabel("€/año (impuestos de hoy)"); ax.set_title("Luz: coste anual según la tarifa")
ax.set_xlim(0, tabla["al año (€)"].max() * 1.15)
plt.tight_layout(); plt.savefig(FIG / "03_escenarios_luz.png"); plt.show()"""),

    md("""### PVPC frente a mi tarifa, factura a factura
Para ver si la diferencia es constante o depende de la época del año."""),
    code("""filas = []
for _, f in luz.iterrows():
    tramo = curva[(curva.fecha >= f.inicio) & (curva.fecha <= f.fin)]
    actual = f[[f"importe_{b}_{p}" for b in ("energia", "peaje", "cargos") for p in P]].sum()
    filas.append({"factura": f.fin.strftime("%b %y"), "Actual (energía+peajes+cargos)": actual,
                  "PVPC (energía+peajes+cargos)": (tramo.kwh * tramo.pvpc_2_0td).sum()})
comp = pd.DataFrame(filas).set_index("factura")
fig, ax = plt.subplots(figsize=(9, 3.6))
comp.plot.bar(ax=ax, color=["#f4a259", "#2a9d8f"], rot=0)
ax.set_ylabel("€ sin impuestos"); ax.set_title("Coste de la energía por factura: tarifa actual frente a PVPC")
ax.legend(frameon=False)
plt.tight_layout(); plt.savefig(FIG / "03_actual_vs_pvpc.png"); plt.show()
print(comp.round(2).to_string())"""),

    md("""### Mirando hacia delante: si el mercado sigue como en los últimos 3 meses
El año comparado mezcla meses de mercado muy barato (febrero–abril) con meses caros. Para decidir qué tarifa contratar ahora, importa más cómo están los precios hoy. Repito la comparación usando solo las 3 últimas facturas y la llevo a un año de consumo."""),
    code("""ult3 = luz.tail(3)
tramo3 = curva[(curva.fecha >= ult3.inicio.min()) & (curva.fecha <= ult3.fin.max())]
dias3 = tramo3.fecha.nunique()
kwh_anio = curva.kwh.sum() * ANUAL
f3 = 365 / dias3

base_comun = (ult3[["importe_potencia_P1", "importe_potencia_P2"]].sum().sum()) * f3
pc3 = ult3[[f"importe_{b}_{p}" for b in ("peaje", "cargos") for p in P]].sum().sum() * f3
cont3 = ult3["alquiler_contador"].sum() * f3
energia3 = ult3[[f"importe_energia_{p}" for p in P]].sum().sum() * f3
pvpc3 = (tramo3.kwh * tramo3.pvpc_2_0td).sum() * f3
kwh3 = tramo3.kwh.sum() * f3

adelante = {
    "Seguir con la indexada actual": con_impuestos(base_comun + pc3 + energia3, cont3),
    "PVPC": con_impuestos(base_comun + 3.113 * kw + pvpc3, cont3),
}
for precio in (0.12, 0.14, 0.16):
    adelante[f"Fija a {precio:.2f} €/kWh"] = con_impuestos(base_comun + pc3 + precio * kwh3, cont3)
adelante = pd.Series(adelante).round(0)
print(f"Con los precios de {ult3.inicio.min():%b} a {ult3.fin.max():%b} llevados a un año ({kwh3:.0f} kWh):")
print(pd.DataFrame({"€/año": adelante, "ahorro €/año": (adelante.iloc[0] - adelante).round(0)}).to_string())
print(f"\\nAhora mismo, una tarifa fija compensa si su precio de energía baja de {energia3 / kwh3:.3f} €/kWh.")"""),

    md("""## 3. Gas: mi tarifa frente a la TUR
La TUR.1 (consumo de hasta 5.000 kWh/año, mi caso: cocina y agua caliente) tiene un término fijo y un término variable que el Gobierno revisa cada trimestre. Los precios no llevan impuestos. Comparo solo término fijo + energía + peaje, porque el resto (alquiler del contador, impuesto de hidrocarburos, cuota GTS, tasa CNMC e IVA) es igual en las dos.

| Trimestre | Término fijo (€/mes) | Término variable (€/kWh) | Fuente |
|---|---|---|---|
| 1T 2026 | 3,93 | 0,04259578 | BOE-A-2025-26707 |
| 2T 2026 | 3,93 | 0,0382 (aprox.) | Prensa (Xataka); no confirmado en el BOE |
| 3T 2026 | 3,93 | 0,04329798 | BOE-A-2026-14233 |
| 4T 2026 | 3,83 | 0,05252590 | BOE-A-2026-20389 |"""),
    code("""TUR = pd.DataFrame({
    "desde": pd.to_datetime(["2026-01-01", "2026-04-01", "2026-07-01", "2026-10-01"]),
    "fijo_mes": [3.93, 3.93, 3.93, 3.83],
    "variable": [0.04259578, 0.0382, 0.04329798, 0.05252590],
})

def coste_tur(inicio, fin, kwh_total):
    dias = pd.date_range(inicio, fin, freq="D")
    tramo = pd.DataFrame({"dia": dias})
    tramo["trimestre"] = np.searchsorted(TUR.desde.values, tramo.dia.values, side="right") - 1
    fijo = sum(TUR.fijo_mes[t] * 12 / 365 for t in tramo.trimestre)
    # El consumo se reparte por igual entre los días de la factura
    variable = sum(TUR.variable[t] * kwh_total / len(dias) for t in tramo.trimestre)
    return fijo, variable

filas = []
for _, f in gas.iterrows():
    fijo_tur, var_tur = coste_tur(f.inicio, f.fin, f.kwh)
    filas.append({"factura": f.fin.strftime("%b %y"), "kwh": f.kwh,
                  "Actual": f.importe_termino_fijo + f.importe_energia + f.importe_peaje,
                  "TUR": fijo_tur + var_tur})
comp_gas = pd.DataFrame(filas)
comp_gas["ahorro"] = comp_gas["Actual"] - comp_gas["TUR"]
print(comp_gas.round(2).to_string(index=False))

dias_gas = gas.dias.sum()
ahorro_gas = comp_gas.ahorro.sum() * 365 / dias_gas * (1 + IVA)
print(f"\\nAhorro estimado pasando el gas a la TUR: ≈ {ahorro_gas:.0f} €/año con IVA")
print(f"Actual: fijo {gas.precio_termino_fijo_eur_dia.iloc[-1] * 365 / 12:.2f} €/mes · energía + peaje {gas.precio_energia_eur_kwh.iloc[-1] + gas.precio_peaje_eur_kwh.iloc[-1]:.4f} €/kWh (última factura)")
print(f"TUR.1 desde octubre: fijo 3,83 €/mes · variable 0,0525 €/kWh")"""),

    md("## 4. Resumen de ahorros por tarifa"),
    code("""ahorro_pvpc = tabla.loc["PVPC", "ahorro al año (€)"]
resumen = pd.DataFrame([
    {"medida": "Luz: pasar al PVPC", "ahorro €/año": ahorro_pvpc, "inversión": 0},
    {"medida": "Luz: tarifa fija a 0,12 €/kWh", "ahorro €/año": tabla.loc["Fija a 0.12 €/kWh", "ahorro al año (€)"], "inversión": 0},
    {"medida": "Gas: pasar a la TUR.1", "ahorro €/año": round(ahorro_gas), "inversión": 0},
])
print(resumen.to_string(index=False))
print("\\nLas dos medidas de luz son alternativas: se elige una de las dos.")"""),

    md("""## Conclusiones (caso real)
1. **La subida del precio viene del mercado, no de un cambio de tarifa.** El precio de la comercializadora sigue al OMIE casi exactamente (correlación 0,98), con unos 4,6 céntimos/kWh de margen medio. Ese margen ha subido en las dos últimas facturas, a 6–7 céntimos. El mercado pasó de 0,014 €/kWh en febrero a 0,18 €/kWh en noviembre.
2. **En el año que llevo, cambiar de tarifa habría ahorrado poco:** unos 23 €/año con el PVPC. Los meses baratos de primavera favorecieron a la indexada.
3. **Con los precios de ahora, la indexada sale cara:** unos 660 €/año si el mercado sigue como de agosto a noviembre. El PVPC ahorraría unos 90 €/año y una tarifa fija de entre 0,12 y 0,16 €/kWh, entre 110 y 200 €/año. Una fija compensa mientras su precio de energía baje de unos 0,21 €/kWh.
4. **El riesgo de elegir fija:** si el mercado vuelve a bajar en primavera, como en 2026, una fija pierde ese abaratamiento. A cambio, el precio no sorprende. Con un consumo tan pequeño, la diferencia en euros es moderada en cualquier caso.
5. **Gas: pasar a la TUR.1 ahorra unos 18 €/año.** El término fijo de la TUR es más caro (3,83 frente a 2,19 €/mes), pero el kWh es bastante más barato (0,053 frente a 0,107 €/kWh de energía + peaje).
6. **Siguiente paso práctico:** buscar en el comparador de la CNMC (comparador.cnmc.gob.es) 2 o 3 ofertas fijas reales para 3,3 kW y unos 1.700 kWh/año. Si alguna baja de 0,21 €/kWh, cambiar antes de la próxima renovación del contrato. Revisar antes que la oferta no tenga permanencia ni servicios añadidos.

*Estas conclusiones describen el caso real. En el repositorio público los notebooks se ejecutan con datos sintéticos, así que las cifras de arriba no coinciden con ellas.*"""),
]

nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
salida = Path(__file__).with_name("03_tarifas.ipynb")
nbf.write(nb, salida)
print("Escrito", salida)
