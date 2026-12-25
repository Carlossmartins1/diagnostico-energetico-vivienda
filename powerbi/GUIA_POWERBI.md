# Guía: montar el cuadro de mando en Power BI (Windows)

Todo está preparado desde el Mac: los datos limpios en CSV, las consultas de Power Query, las medidas DAX y el tema de colores. En Windows solo hay que pegar y colocar los gráficos. Tiempo estimado: 1–2 horas la primera vez.

## Qué hay en esta carpeta

| Archivo | Para qué sirve |
|---|---|
| `GUIA_POWERBI.md` | Esta guía |
| `consultas_power_query.m` | Las 15 consultas para cargar los datos (paso 3) |
| `medidas.dax` | Todas las medidas DAX (paso 5) |
| `tema_diagnostico.json` | Colores y tipografías del informe (paso 2) |

Los datos están en otra carpeta, porque se generan desde el Mac (paso 1).

---

## Paso 1 · En el Mac: generar los CSV y llevarlos al Windows

```bash
cd "~/Desktop/Claude Code 2026/diagnostico-energetico-vivienda"
.venv/bin/python src/exportar_powerbi.py                      # datos reales → data/real_local/powerbi/
DIAG_DATOS=sintetico .venv/bin/python src/exportar_powerbi.py # datos de ejemplo → data/sintetico/powerbi/
```

Copia al Windows (USB, OneDrive…):
- La carpeta `data/real_local/powerbi/`, renombrada a **`powerbi_datos`**. Son 13 CSV.
- Esta carpeta `powerbi/`.

Para el portfolio público usa los datos de ejemplo: `data/sintetico/powerbi/`.

## Paso 2 · Abrir Power BI y aplicar el tema
1. Instala **Power BI Desktop**: es gratis, desde Microsoft Store.
2. **Archivo → Opciones y configuración → Opciones → Configuración regional**: idioma **Español (España)**, para que salgan € y comas decimales.
3. **Vista → Temas → Examinar temas** → `tema_diagnostico.json`.

## Paso 3 · Cargar los datos con Power Query
1. **Inicio → Transformar datos** para abrir Power Query.
2. **Inicio → Administrar parámetros → Nuevo parámetro**:
   - Nombre: `RutaDatos`
   - Tipo: Texto
   - Valor actual: la ruta de tu carpeta `powerbi_datos`, **acabada en `\`**. Ejemplo: `C:\Users\TU_USUARIO\Documents\powerbi_datos\`
3. Para cada bloque de `consultas_power_query.m` (menos el de `RutaDatos`, que ya está creado):
   1. **Nueva consulta → Consulta en blanco**.
   2. **Editor avanzado**: borra lo que haya y pega el bloque, sin la línea `// ===== nombre =====`.
   3. Renombra la consulta con ese nombre: `fnLeerCsv`, `dim_fecha`, `hechos_consumo_horario`…
   4. Crea **`fnLeerCsv` la primera**: las demás la usan.
4. Comprueba que cada tabla se ve con sus columnas y sin errores.
5. **Inicio → Cerrar y aplicar**.

> Los CSV usan punto decimal. Las consultas ya lo tienen en cuenta (referencia `en-US`), así que no cambies la configuración regional de Power Query.

## Paso 4 · Modelo y relaciones
En la vista **Modelo**:
1. Relación **`dim_fecha[fecha]` (1) → `hechos_consumo_horario[fecha]` (*)**, filtro de dirección única.
2. Relación **`dim_fecha[fecha]` (1) → `potencias_max[fecha]` (*)**.
3. Selecciona `dim_fecha` → **Marcar como tabla de fechas** → columna `fecha`.
4. En `dim_fecha`, selecciona la columna `dia_semana` → **Ordenar por columna** → `dia_semana_num`.
5. El resto de tablas (facturas, tarifas, gas_tur, solar, medidas, kpis) son resultados ya calculados y van sueltas, sin relaciones.

## Paso 5 · Medidas DAX
1. **Inicio → Especificar datos** → deja la tabla vacía y llámala `_Medidas` → **Cargar**.
2. Con `_Medidas` seleccionada, **Nueva medida** y pega cada medida de `medidas.dax`. Cada medida es una línea `Nombre = ...` o un bloque que acaba antes de la siguiente.
3. Formato recomendado:
   - Medidas en € → Moneda, 0 decimales.
   - Medidas €/kWh → 3 decimales.
   - Medidas en % → Porcentaje, 0 decimales.
4. Borra la columna vacía que crea "Especificar datos". La tabla `_Medidas` pasará a mostrarse arriba con el icono de calculadora.

## Paso 6 · Páginas del informe
Cinco páginas, igual que el informe PDF y la app de Streamlit. Lienzo 16:9.

### Página 1 · Resumen
- **4 tarjetas:** `Luz € al año` · `Gas € al año` · `Consumo kWh/día` · `Ahorro sin inversión €/año` (este en verde).
- **Tabla** de `medidas`: medida, ahorro_eur_anio, inversion_eur, retorno_anios, nota. Ordenada por `retorno_anios`.
- **Barras horizontales:** eje `medidas[medida]`, valor `Ahorro medida €/año`.
- **Cuadro de texto:** "Las medidas que ahorran kWh se valoran con el precio de la tarifa fija recomendada."

### Página 2 · Factura
- **Columnas apiladas:** eje `facturas_luz_conceptos[factura]`, leyenda `concepto`, valor `Importe concepto €`.
- **Líneas:** eje `facturas_luz[factura]`, valores `Precio energía €/kWh` y `Coste total €/kWh`.
- **Columnas:** eje `dim_fecha[mes]`, valor `Potencia máxima kW`. En **Análisis**, añade una **línea constante** en 3,3 kW con la etiqueta "Contratada".
- **Tarjetas:** `% Parte fija luz` · `Potencia máxima kW` · `Meses por encima de la contratada`.

### Página 3 · Consumo
- **Líneas:** eje `dim_fecha[fecha]`, valor `Consumo kWh`. Añade una línea de tendencia en Análisis.
- **Mapa de calor (matriz):**
  - Filas `dim_fecha[dia_semana]`, columnas `hechos_consumo_horario[hora]`, valor `Consumo Wh medio por hora`.
  - Formato condicional → Color de fondo → escala de amarillo a rojo.
- **Anillo:** leyenda `hechos_consumo_horario[periodo]`, valor `Consumo kWh`. Colores: P1 rojo, P2 naranja, P3 verde.
- **Tarjetas:** `Consumo base W` · `% Consumo base`.
- **Segmentadores:** `dim_fecha[mes]` y `dim_fecha[tipo_dia]`.

### Página 4 · Tarifas
- **Barras horizontales:** eje `tarifas_escenarios[tarifa]`, valor `Coste tarifa €/año`. Etiquetas de datos activadas.
- **Líneas:** eje `indexada_vs_omie[factura]`, valores `omie_eur_kwh` y `comercializadora_eur_kwh`.
- **Columnas agrupadas:** eje `gas_tur[factura]`, valores `actual` y `tur`.
- **Tarjetas:** `KPI umbral tarifa fija` · `Margen comercializadora €/kWh` · `Ahorro gas TUR €`.

### Página 5 · Autoconsumo
- **Segmentadores** de `solar_escenarios`: `instalacion` y `precio_luz`, en selección única.
- **4 tarjetas:** `Solar producción kWh` · `Solar autoconsumo %` · `Solar ahorro €/año` · `Solar retorno años`.
- **Áreas:**
  - Eje `solar_perfil_horario[hora]`, valores `produccion_kwh`, `autoconsumo_kwh` y `consumo_kwh`.
  - Segmentador propio con `solar_perfil_horario[escenario]` (son tablas separadas).
- **Cuadro de texto con los supuestos:** "PVGIS año tipo 2023, Madrid. 800 € el kit de balcón y 2.700 € el tejado (orientativos)."

## Paso 7 · Guardar y sacar capturas
- Guarda como `diagnostico_energetico.pbix`.
  - Con **datos reales**, no lo subas a GitHub. La carpeta `powerbi/` ignora los `.pbix` salvo el de ejemplo.
  - Para el portfolio, haz una copia apuntando `RutaDatos` a los datos sintéticos y guárdala como `diagnostico_energetico_ejemplo.pbix`.
- **Exportar → PDF**, y capturas de cada página en `powerbi/capturas/` para Malt y el README.

## Paso 8 · Actualizar con datos nuevos
Cuando lleguen facturas nuevas:
1. En el Mac, ejecuta otra vez `extraer_facturas.py` y `exportar_powerbi.py`.
2. Copia los CSV a `powerbi_datos`.
3. En Power BI, pulsa **Inicio → Actualizar**.

No hay que tocar nada más.

## Problemas típicos
| Problema | Solución |
|---|---|
| "No se encuentra el archivo" | `RutaDatos` debe acabar en `\` y apuntar a la carpeta con los 13 CSV |
| Números ×1.000.000 o como texto | La consulta no usa `"en-US"`: vuelve a pegar el bloque tal cual |
| Días de la semana en orden alfabético | Paso 4.4: ordenar `dia_semana` por `dia_semana_num` |
| La matriz no colorea | Formato condicional → Color de fondo → sobre `Consumo Wh medio por hora` |
