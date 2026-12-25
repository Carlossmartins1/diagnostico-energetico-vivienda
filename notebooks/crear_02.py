"""Genera notebooks/02_perfil_consumo.ipynb (se ejecuta después con nbconvert)."""
from pathlib import Path

import nbformat as nbf

nb = nbf.v4.new_notebook()
md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell

nb.cells = [
    md("""# 02 · Perfil de consumo

**Preguntas que responde este notebook**
1. ¿Cuándo consumo: a qué horas, qué días y en qué meses?
2. ¿Cuánto gasta la casa "sin hacer nada" (consumo base)?
3. ¿Cómo se reparte mi consumo entre punta, llano y valle?
4. ¿Cuánto ahorraría moviendo consumo a horas más baratas?

**Datos:** curva horaria de Datadis (`data/real_local/datadis/Consumo_*.csv`) y las facturas procesadas en el notebook 01."""),
    code("""import os
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

RAIZ = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
MODO = os.environ.get("DIAG_DATOS", "real_local")  # "real_local" o "sintetico"
DATOS = RAIZ / "data" / MODO
FIG = RAIZ / "informe" / ("figuras" if MODO == "real_local" else "figuras_sintetico")
FIG.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.3, "font.size": 10})
COLOR_P = {"P1": "#bc4b51", "P2": "#f4a259", "P3": "#2a9d8f"}
DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]"""),

    md("""## 1. Preparar la curva
Datadis da la hora de **fin** de cada intervalo (`01:00` es el consumo de 00:00 a 01:00). La convierto en hora de inicio (0–23).
Los días del cambio de hora tienen 23 horas (29/03) y 25 horas (25/10). Los dejo tal cual: el total del día es correcto y solo afecta a una hora."""),
    code("""curva = pd.read_csv(next((DATOS / "datadis").glob("Consumo_*.csv")), sep=";", decimal=",")
curva = curva[["fecha", "hora", "consumo_kWh"]].rename(columns={"consumo_kWh": "kwh"})
curva["fecha"] = pd.to_datetime(curva["fecha"])
curva["hora"] = curva["hora"].str.slice(0, 2).astype(int) - 1
curva["dia_semana"] = curva["fecha"].dt.day_of_week
curva["mes"] = curva["fecha"].dt.to_period("M")

print(f"{curva.fecha.min():%d/%m/%Y} → {curva.fecha.max():%d/%m/%Y} · {curva.fecha.nunique()} días · {len(curva)} horas")
print(f"Consumo total: {curva.kwh.sum():.0f} kWh · media {curva.kwh.mean() * 1000:.0f} Wh por hora · máximo horario {curva.kwh.max():.2f} kWh")"""),

    md("""## 2. Periodos de la tarifa 2.0TD
- **P1 (punta):** de lunes a viernes, de 10 a 14 h y de 18 a 22 h.
- **P2 (llano):** de lunes a viernes, de 8 a 10 h, de 14 a 18 h y de 22 a 24 h.
- **P3 (valle):** de 0 a 8 h todos los días, y fines de semana y festivos nacionales enteros.

Compruebo el resultado con el reparto que aparece en las facturas."""),
    code("""FESTIVOS = pd.to_datetime(["2026-01-01", "2026-01-06", "2026-05-01", "2026-08-15", "2026-10-12",
                           "2026-11-01", "2026-12-06", "2026-12-08", "2026-12-25"])

def periodo(fila):
    if fila.dia_semana >= 5 or fila.fecha in FESTIVOS or fila.hora < 8:
        return "P3"
    if 10 <= fila.hora < 14 or 18 <= fila.hora < 22:
        return "P1"
    return "P2"

curva["periodo"] = curva.apply(periodo, axis=1)

luz = pd.read_csv(DATOS / "procesado" / "facturas_luz.csv", parse_dates=["inicio", "fin"])
filas = []
for _, f in luz.iterrows():
    tramo = curva[(curva.fecha >= f.inicio) & (curva.fecha <= f.fin)]
    calc = tramo.groupby("periodo").kwh.sum()
    filas.append({"factura": f.fin.strftime("%b %y"),
                  **{f"{p} factura": f[f"kwh_{p}"] for p in ("P1", "P2", "P3")},
                  **{f"{p} curva": round(calc.get(p, 0), 1) for p in ("P1", "P2", "P3")}})
control = pd.DataFrame(filas)
print(control.to_string(index=False))
dif = sum((control[f"{p} factura"] - control[f"{p} curva"]).abs().sum() for p in ("P1", "P2", "P3"))
total_facturas = sum(control[f"{p} factura"].sum() for p in ("P1", "P2", "P3"))
print(f"\\nDiferencia total entre factura y curva: {dif:.1f} kWh de {total_facturas:.0f} kWh ({dif / total_facturas * 100:.1f} %)")"""),

    md("## 3. Consumo diario y mensual"),
    code("""diario = curva.groupby("fecha").kwh.sum()
fig, ax = plt.subplots(figsize=(10, 3.6))
ax.plot(diario.index, diario.values, color="#8d99ae", lw=0.8, label="Diario")
ax.plot(diario.index, diario.rolling(7, center=True).mean(), color="#2a6f97", lw=2, label="Media de 7 días")
ax.set_ylabel("kWh/día"); ax.set_title("Consumo diario")
ax.legend(frameon=False)
plt.tight_layout(); plt.savefig(FIG / "02_consumo_diario.png"); plt.show()

mensual = curva.groupby("mes").agg(kwh=("kwh", "sum"), dias=("fecha", "nunique"))
mensual["kwh_dia"] = mensual.kwh / mensual.dias
print(mensual.round(2).to_string())
print(f"\\nDía de más consumo: {diario.idxmax():%d/%m/%Y} ({diario.max():.1f} kWh) · día medio: {diario.mean():.1f} kWh")"""),

    md("""## 4. ¿A qué horas consumo?
Mapa de calor del consumo medio por hora y día de la semana. Cuanto más oscuro, más consumo."""),
    code("""mapa = curva.pivot_table(index="dia_semana", columns="hora", values="kwh", aggfunc="mean") * 1000
fig, ax = plt.subplots(figsize=(10, 3.4))
im = ax.imshow(mapa.values, aspect="auto", cmap="YlOrRd")
ax.set_yticks(range(7), DIAS); ax.set_xticks(range(0, 24, 2), [f"{h}h" for h in range(0, 24, 2)])
ax.grid(False); ax.set_title("Consumo medio por hora y día (Wh)")
fig.colorbar(im, ax=ax, label="Wh")
plt.tight_layout(); plt.savefig(FIG / "02_mapa_calor.png"); plt.show()

perfil = curva.assign(tipo=np.where(curva.dia_semana >= 5, "Fin de semana", "Laborable"))
perfil = perfil.pivot_table(index="hora", columns="tipo", values="kwh", aggfunc="mean") * 1000
fig, ax = plt.subplots(figsize=(10, 3.4))
for col, color in [("Laborable", "#2a6f97"), ("Fin de semana", "#f4a259")]:
    ax.plot(perfil.index, perfil[col], "o-", ms=3, label=col, color=color)
for ini, fin in [(10, 14), (18, 22)]:
    ax.axvspan(ini - 0.5, fin - 0.5, color=COLOR_P["P1"], alpha=0.08)
ax.set_xticks(range(0, 24, 2)); ax.set_xlabel("Hora del día"); ax.set_ylabel("Wh")
ax.set_title("Perfil medio de un día (sombreado: horas punta P1 en laborables)")
ax.legend(frameon=False)
plt.tight_layout(); plt.savefig(FIG / "02_perfil_dia.png"); plt.show()"""),

    md("""## 5. Consumo base
Es lo que gasta la casa cuando "no se usa nada": frigorífico, router, aparatos en espera. Lo estimo como el consumo mínimo de cada noche (de 2 a 6 h). Uso la mediana del periodo para que un día raro no lo distorsione."""),
    code("""# Precio variable de 1 kWh en cada periodo, con los precios de la última factura e impuestos incluidos
ult = luz.iloc[-1]
tipo_iee = ult["impuesto_electricidad"] / (ult[[c for c in luz.columns if c.startswith("importe_")]].sum())
iva = ult["iva_pct"] / 100
precio_p = {p: sum(ult[f"precio_{b}_{p}_eur_kwh"] for b in ("energia", "peaje", "cargos")) * (1 + tipo_iee) * (1 + iva)
            for p in ("P1", "P2", "P3")}
# El consumo base es constante, así que su precio medio se pondera por las horas de cada periodo
horas_p = curva.periodo.value_counts(normalize=True)
precio_base = sum(precio_p[p] * horas_p[p] for p in precio_p)

noche = curva[curva.hora.between(2, 5)]
base_w = noche.groupby("fecha").kwh.min().median() * 1000
base_kwh_anio = base_w / 1000 * 24 * 365
consumo_anio = curva.kwh.sum() * 365 / curva.fecha.nunique()
print(f"Consumo base ≈ {base_w:.0f} W continuos → {base_kwh_anio:.0f} kWh/año ({base_kwh_anio / consumo_anio * 100:.0f} % de mi consumo)")
print(f"A {precio_base:.3f} €/kWh (precio variable medio, con impuestos) supone ≈ {base_kwh_anio * precio_base:.0f} €/año")
print(f"Cada 10 W de consumo base que elimine ahorran ≈ {10 / 1000 * 24 * 365 * precio_base:.0f} €/año")"""),

    md("## 6. Reparto entre punta, llano y valle"),
    code("""reparto = curva.groupby("periodo").kwh.sum()
pct = reparto / reparto.sum() * 100
fig, ax = plt.subplots(figsize=(6, 3))
ax.barh(["Consumo"], [pct["P1"]], color=COLOR_P["P1"], label=f"P1 punta {pct['P1']:.0f} %")
ax.barh(["Consumo"], [pct["P2"]], left=[pct["P1"]], color=COLOR_P["P2"], label=f"P2 llano {pct['P2']:.0f} %")
ax.barh(["Consumo"], [pct["P3"]], left=[pct["P1"] + pct["P2"]], color=COLOR_P["P3"], label=f"P3 valle {pct['P3']:.0f} %")
ax.set_xlim(0, 100); ax.set_xlabel("%"); ax.grid(False)
ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.35))
ax.set_title("Reparto del consumo por periodo")
plt.tight_layout(); plt.savefig(FIG / "02_reparto_periodos.png"); plt.show()
print(reparto.round(0).to_string())"""),

    md("""## 7. ¿Cuánto ahorraría moviendo consumo a horas valle?
Con los precios de la última factura (energía + peajes + cargos de cada periodo), calculo cuánto cuesta 1 kWh en cada periodo y lo que ahorraría pasando parte del consumo de P1 a P3. Ejemplos: poner la lavadora o el lavavajillas de noche o el fin de semana."""),
    code("""print("Precio por kWh en cada periodo (última factura, con impuestos):")
for p, v in precio_p.items():
    print(f"  {p}: {v:.3f} €/kWh")

p1_anio = reparto["P1"] * 365 / curva.fecha.nunique()
for mover in (0.10, 0.25, 0.50):
    ahorro = p1_anio * mover * (precio_p["P1"] - precio_p["P3"])
    print(f"Mover el {mover:.0%} de mi consumo punta a valle: ≈ {ahorro:.1f} €/año")"""),

    md("""## Conclusiones (caso real)
1. **Los datos son fiables.** La curva de Datadis y las facturas se diferencian en solo un 0,6 % por periodo, así que todo lo que sigue se apoya en datos comprobados.
2. **Consumo bajo: unos 4,8 kWh al día.** En verano sube con fuerza: julio está en 7,1 kWh/día y abril en 3,1, lo que apunta a aire acondicionado o ventiladores.
3. **Consumo concentrado por la tarde y la noche.** Los laborables casi no hay consumo de 8 a 14 h. Hay un pico fuerte a las 15 h y otro tramo alto de 20 a 24 h. Los fines de semana el consumo es más bajo.
4. **El consumo base es la palanca más interesante.** Son unos 77 W continuos: el 38 % de todo mi consumo y unos 234 €/año. Cada 10 W que quite ahorran unos 30 €/año. Siguiente paso práctico: medir con un enchufe medidor el frigorífico, el router y los aparatos en espera.
5. **Mover consumo de horario apenas da dinero.** Ya consumo el 46 % en valle, y con la tarifa actual P1 y P3 solo se diferencian en 0,13 €/kWh. Mover la mitad del consumo punta a valle ahorraría unos 26 €/año. Tiene sentido si es fácil (lavadora o lavavajillas programados), pero no es lo prioritario.

*Estas conclusiones describen el caso real. En el repositorio público los notebooks se ejecutan con datos sintéticos, así que las cifras de arriba no coinciden con ellas.*"""),
]

nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
salida = Path(__file__).with_name("02_perfil_consumo.ipynb")
nbf.write(nb, salida)
print("Escrito", salida)
