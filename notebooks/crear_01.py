"""Genera notebooks/01_factura_y_potencia.ipynb (se ejecuta después con nbconvert)."""
from pathlib import Path

import nbformat as nbf

nb = nbf.v4.new_notebook()
md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell

nb.cells = [
    md("""# 01 · Factura y potencia

**Preguntas que responde este notebook**
1. ¿Cuánto pago al año de luz y de gas, y por qué conceptos?
2. ¿Qué parte de la factura es fija (la pago aunque no consuma) y qué parte depende del consumo?
3. ¿Cómo ha cambiado el precio de la energía a lo largo del año?
4. ¿Tengo bien ajustada la potencia contratada?

**Datos:** `data/real_local/procesado/facturas_luz.csv` y `facturas_gas.csv` (salen de `src/extraer_facturas.py`) y el CSV de potencias máximas de Datadis."""),
    code("""import os
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

RAIZ = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
MODO = os.environ.get("DIAG_DATOS", "real_local")  # "real_local" o "sintetico"
DATOS = RAIZ / "data" / MODO
FIG = RAIZ / "informe" / ("figuras" if MODO == "real_local" else "figuras_sintetico")
FIG.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.3, "font.size": 10})
COLORES = {"Potencia": "#2a6f97", "Energía": "#f4a259", "Contador": "#8d99ae",
           "Impuestos": "#bc4b51", "Cargos puntuales": "#6a4c93"}

luz = pd.read_csv(DATOS / "procesado" / "facturas_luz.csv", parse_dates=["inicio", "fin"])
gas = pd.read_csv(DATOS / "procesado" / "facturas_gas.csv", parse_dates=["inicio", "fin"])
print(f"Luz: {len(luz)} facturas, {luz.dias.sum()} días · Gas: {len(gas)} facturas, {gas.dias.sum()} días")"""),

    md("## 1. Luz: cuánto pago y por qué"),
    code("""P = ["P1", "P2", "P3"]
luz["Potencia"] = luz[["importe_potencia_P1", "importe_potencia_P2"]].sum(axis=1)
luz["Energía"] = luz[[f"importe_{b}_{p}" for b in ("peaje", "cargos", "energia") for p in P]].sum(axis=1)
luz["Contador"] = luz["alquiler_contador"]
luz["Impuestos"] = luz["impuesto_electricidad"] + luz["iva"]
luz["mes"] = luz["fin"].dt.strftime("%b %y")
conceptos = ["Potencia", "Energía", "Contador", "Impuestos"]

fig, ax = plt.subplots(figsize=(9, 4))
abajo = 0
for c in conceptos:
    ax.bar(luz["mes"], luz[c], bottom=abajo, label=c, color=COLORES[c])
    abajo = abajo + luz[c]
ax.set_ylabel("€ por factura")
ax.set_title("Luz: importe de cada factura por concepto")
ax.legend(ncol=4, frameon=False, loc="upper left")
plt.tight_layout(); plt.savefig(FIG / "01_luz_conceptos.png"); plt.show()

anual = 365 / luz.dias.sum()
resumen = (luz[conceptos].sum() * anual).round(2)
print("Luz, estimación anual (€):")
print(resumen.to_string())
print(f"TOTAL ≈ {resumen.sum():.0f} €/año · consumo ≈ {luz.kwh_total.sum() * anual:.0f} kWh/año")"""),

    md("""## 2. Luz: parte fija y parte variable
La **parte fija** es lo que pago aunque no encienda nada: potencia contratada y alquiler del contador. La **variable** es la energía (peajes, cargos y coste de la energía). Los impuestos se reparten entre las dos en proporción."""),
    code("""base_fija = luz["Potencia"] + luz["Contador"]
base_var = luz["Energía"]
peso_fijo = base_fija / (base_fija + base_var)
luz["Fijo"] = base_fija + luz["Impuestos"] * peso_fijo
luz["Variable"] = base_var + luz["Impuestos"] * (1 - peso_fijo)

fijo_pct = luz["Fijo"].sum() / luz["total"].sum() * 100
print(f"Parte fija: {fijo_pct:.0f} % de lo pagado · parte variable: {100 - fijo_pct:.0f} %")

fig, ax = plt.subplots(figsize=(9, 3.6))
ax.bar(luz["mes"], luz["Fijo"], label="Fijo (potencia + contador)", color="#2a6f97")
ax.bar(luz["mes"], luz["Variable"], bottom=luz["Fijo"], label="Variable (energía)", color="#f4a259")
ax.set_ylabel("€ por factura"); ax.set_title("Luz: fijo frente a variable")
ax.legend(frameon=False)
plt.tight_layout(); plt.savefig(FIG / "01_luz_fijo_variable.png"); plt.show()"""),

    md("""## 3. Luz: cómo ha cambiado el precio
Separo dos precios:
- **Precio de la energía** (lo que fija la comercializadora): `coste de la energía / kWh`.
- **Precio total por kWh** (lo que de verdad me cuesta cada kWh con todo incluido): `total de la factura / kWh`."""),
    code("""luz["precio_energia"] = luz[[f"importe_energia_{p}" for p in P]].sum(axis=1) / luz["kwh_total"]
luz["peajes_cargos"] = luz[[f"importe_{b}_{p}" for b in ("peaje", "cargos") for p in P]].sum(axis=1) / luz["kwh_total"]
luz["precio_total"] = luz["total"] / luz["kwh_total"]

fig, ax = plt.subplots(figsize=(9, 3.8))
ax.plot(luz["mes"], luz["precio_energia"], "o-", label="Precio de la energía (comercializadora)", color="#f4a259")
ax.plot(luz["mes"], luz["peajes_cargos"], "o-", label="Peajes y cargos (regulados)", color="#8d99ae")
ax.plot(luz["mes"], luz["precio_total"], "o--", label="Coste total por kWh (todo incluido)", color="#bc4b51")
ax.set_ylabel("€/kWh"); ax.set_title("Luz: evolución del precio")
ax.legend(frameon=False)
plt.tight_layout(); plt.savefig(FIG / "01_luz_precio.png"); plt.show()

print(luz[["mes", "precio_energia", "peajes_cargos", "precio_total"]].round(3).to_string(index=False))
sube = luz["precio_energia"].iloc[-1] / luz["precio_energia"].iloc[0]
print(f"\\nEl precio de la energía de la última factura es {sube:.1f} veces el de la primera.")"""),

    md("""## 4. Potencia contratada: ¿está bien ajustada?
Comparo la potencia contratada (3,3 kW) con la máxima que he demandado cada mes según Datadis (máximos cuartohorarios)."""),
    code("""pot = pd.read_csv(next((DATOS / "datadis").glob("Potencias_*.csv")), sep=";", decimal=",")
pot["fecha"] = pd.to_datetime(pot["fechaMaximo"])
pot["mes"] = pot["fecha"].dt.to_period("M")
max_mes = pot.groupby("mes")["maximoPotenciaDemandadaKW"].max()
CONTRATADA = luz["potencia_kw_P1"].iloc[-1]

fig, ax = plt.subplots(figsize=(9, 3.6))
ax.bar(max_mes.index.strftime("%b %y"), max_mes.values, color="#2a6f97", label="Máximo del mes")
ax.axhline(CONTRATADA, color="#bc4b51", ls="--", label=f"Contratada: {CONTRATADA} kW")
ax.set_ylabel("kW"); ax.set_title("Potencia máxima demandada cada mes")
ax.set_ylim(0, max(max_mes.max(), CONTRATADA) * 1.25)
ax.legend(frameon=False, loc="upper left", ncol=2)
plt.tight_layout(); plt.savefig(FIG / "01_potencia.png"); plt.show()

ultima = luz.iloc[-1]
tipo_iee = ultima["impuesto_electricidad"] / (ultima["Potencia"] + ultima["Energía"])
precio_kw_anio = (ultima["precio_potencia_P1_eur_kw_dia"] + ultima["precio_potencia_P2_eur_kw_dia"]) * 365
coste_kw_con_impuestos = precio_kw_anio * (1 + tipo_iee) * (1 + ultima["iva_pct"] / 100)
print(f"Máximo del periodo: {max_mes.max():.2f} kW · meses por encima de la contratada: {(max_mes > CONTRATADA).sum()}")
print(f"Cada kW contratado cuesta ≈ {coste_kw_con_impuestos:.1f} €/año con impuestos")
for nueva in (3.0, 3.45, 4.0):
    dif = (CONTRATADA - nueva) * coste_kw_con_impuestos
    print(f"  Cambiar a {nueva} kW: {'ahorro' if dif > 0 else 'coste extra'} de {abs(dif):.1f} €/año")"""),

    md("""## 5. Impuestos: el cambio de junio
Entre marzo y mayo las facturas llevaban impuestos rebajados por medidas temporales: IVA al 10 % e impuesto eléctrico al 0,5 %. Desde junio volvieron al IVA del 21 % y al impuesto eléctrico del 5,11 %."""),
    code("""luz["tipo_iee_pct"] = luz["impuesto_electricidad"] / (luz["Potencia"] + luz["Energía"]) * 100
luz["impuestos_sobre_base_pct"] = luz["Impuestos"] / (luz["total"] - luz["Impuestos"]) * 100
print(luz[["mes", "iva_pct", "tipo_iee_pct", "impuestos_sobre_base_pct"]].round(1).to_string(index=False))
rebajado = luz.loc[luz.iva_pct == 10, "impuestos_sobre_base_pct"].mean()
normal = luz.loc[luz.iva_pct == 21, "impuestos_sobre_base_pct"].mean()
print(f"\\nCon impuestos rebajados pagaba ≈ {rebajado:.0f} % de impuestos sobre la factura; con los normales, ≈ {normal:.0f} %.")"""),

    md("""## 6. Gas: cuánto pago y qué parte es fija
Ojo: las facturas de gas van de febrero a octubre, sin los meses más fríos, así que la estimación anual se queda corta si hay calefacción de gas."""),
    code("""gas["Fijo"] = gas["importe_termino_fijo"] + gas["alquiler_contador"]
gas["Energía"] = gas["importe_energia"] + gas["importe_peaje"] + gas["impuesto_hidrocarburos"] + gas["cuota_gts"] + gas["tasa_cnmc"]
gas["Cargos puntuales"] = gas["otros_cargos"]
gas["Impuestos"] = gas["iva"]
gas["mes"] = gas["fin"].dt.strftime("%b %y")

fig, ax = plt.subplots(figsize=(8, 3.6))
abajo = 0
for c, color in [("Fijo", "#2a6f97"), ("Energía", "#f4a259"), ("Cargos puntuales", "#6a4c93"), ("Impuestos", "#bc4b51")]:
    ax.bar(gas["mes"], gas[c], bottom=abajo, label=c, color=color)
    abajo = abajo + gas[c]
ax.set_ylabel("€ por factura"); ax.set_title("Gas: importe de cada factura por concepto")
ax.legend(ncol=4, frameon=False, loc="upper right")
plt.tight_layout(); plt.savefig(FIG / "01_gas_conceptos.png"); plt.show()

anual_g = 365 / gas.dias.sum()
iva_g = 1 + gas["iva_pct"].iloc[-1] / 100
fijo_anual = (gas["precio_termino_fijo_eur_dia"].iloc[-1] + gas["alquiler_contador"].sum() / gas["dias"].sum()) * 365 * iva_g
kwh_anual = gas["kwh"].sum() * anual_g
total_anual = (gas["total"].sum() - gas["otros_cargos"].sum() * iva_g) * anual_g
print(f"Gas, estimación anual sin cargos puntuales: ≈ {total_anual:.0f} €/año por ≈ {kwh_anual:.0f} kWh")
print(f"  De eso, fijo (término fijo + contador, con IVA): ≈ {fijo_anual:.0f} €/año ({fijo_anual / total_anual * 100:.0f} %)")
print(f"  Coste total por kWh de gas: ≈ {total_anual / kwh_anual:.3f} €/kWh")
print(f"  Cargos puntuales en el periodo: {gas['otros_cargos'].sum():.2f} € ({'; '.join(gas.loc[gas.otros_cargos > 0, 'otros_cargos_detalle'])})")"""),
    md("""## Conclusiones (caso real)
1. **Luz: unos 520 €/año por unos 1.770 kWh.** El 76 % de lo que pago depende del consumo y solo el 24 % es fijo, así que el ahorro está en el precio de la energía y en cuánto consumo, no en la potencia.
2. **El precio de la energía se ha multiplicado por 5,5** en el año (de 0,044 a 0,241 €/kWh). Cada kWh me cuesta ya 0,44 € con todo incluido, frente a 0,17 € en febrero. Hay que mirar el contrato (¿precio indexado al mercado? ¿descuento de bienvenida que se acabó?) y compararlo con el PVPC y con ofertas de precio fijo. Se hace en el notebook 03, y el momento para cambiar es la próxima renovación del contrato.
3. **Los impuestos volvieron a la normalidad en junio:** pasaron de suponer un 11 % de la factura a un 27 %. Se debe a la ley, no a mi consumo, pero explica parte de la subida desde el verano.
4. **La potencia de 3,3 kW está bien ajustada.** El pico más alto fue de 3,56 kW. Bajar a 3,0 kW solo ahorraría unos 11 €/año y haría saltar el limitador, así que no compensa.
5. **Gas: unos 157 €/año, de los que unos 40 € son fijos (26 %).** Sale a 0,108 €/kWh. Faltan los meses de invierno, así que la cifra real será algo mayor si hay calefacción de gas. En el notebook 03 veré si compensa mantenerlo según para qué se use (cocina, agua caliente, calefacción).

*Estas conclusiones describen el caso real. En el repositorio público los notebooks se ejecutan con datos sintéticos, así que las cifras de arriba no coinciden con ellas.*"""),
]

nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
salida = Path(__file__).with_name("01_factura_y_potencia.ipynb")
nbf.write(nb, salida)
print("Escrito", salida)
