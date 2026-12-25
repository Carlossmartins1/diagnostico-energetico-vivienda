# Contexto para el agente: montar el cuadro de mando en Power BI

Eres un agente con acceso a un Windows con Power BI Desktop. Tu tarea es montar el cuadro de mando del proyecto **"Diagnóstico energético de una vivienda"** a partir de datos y código ya preparados. No tienes que analizar nada ni cambiar los datos: los CSV ya tienen todos los cálculos hechos. Sigue este documento al pie de la letra.

## 0. Qué es el proyecto (en 5 líneas)
El autor (Data Scientist, freelance en Malt) ha analizado el consumo de luz y gas de su piso de alquiler: 15 facturas en PDF y 7.752 horas de consumo de Datadis. El análisis se hizo en Python (Mac) y ya tiene un informe PDF y una app de Streamlit. Falta la versión en Power BI, que irá a su portfolio de Malt. Las cifras de Power BI deben coincidir con las de Python (tabla de control del paso 7).

## 1. Definición de terminado
1. `diagnostico_energetico.pbix`: con los **datos reales**, para uso personal. **No se publica en ningún sitio.**
2. `diagnostico_energetico_ejemplo.pbix`: el mismo informe apuntando a los **datos sintéticos**. Es el que puede ir al portfolio.
3. Las 5 páginas del paso 6, con el tema aplicado y sin errores en ningún visual.
4. Todas las medidas de la tabla de control (paso 7) con el valor esperado (±0,5 %).
5. Exportación a PDF de los dos `.pbix` y una captura PNG de cada página del de ejemplo, en `capturas\`.
6. Un breve informe final para el autor: qué hiciste, qué medidas cuadran y cualquier problema encontrado.

## 2. Reglas
- **No publiques nada.** Nada de "Publicar" en Power BI Service, nada de compartir y nada de subir a la nube. Si Power BI pide iniciar sesión, cancela y sigue sin cuenta: Desktop funciona sin ella.
- **No modifiques los CSV.** Si algo no cuadra, para y cuéntalo en el informe final. No inventes datos.
- **No escribas contraseñas ni credenciales en ningún sitio.**
- Si un paso falla 2–3 veces, anótalo y continúa con lo demás. Al final explica qué quedó pendiente.

## 3. Archivos que tendrás (carpeta `powerbi_windows`, del zip)

```
powerbi_windows\
├── CONTEXTO_AGENTE_POWERBI.md   ← este documento
├── GUIA_POWERBI.md              ← la misma guía para humanos (mismos pasos, más resumida)
├── consultas_power_query.m      ← 15 consultas M (parámetro, función y 13 tablas)
├── medidas.dax                  ← 38 medidas DAX
├── tema_diagnostico.json        ← tema de colores
├── datos_reales\                ← 13 CSV (datos reales)
├── datos_sinteticos\            ← 13 CSV (misma estructura, datos de ejemplo)
└── referencia\                  ← capturas de la app de Streamlit y gráficos del informe (cómo debe verse)
```

Formato de los CSV: UTF-8, separador **coma**, decimales con **punto**, fechas `AAAA-MM-DD`, con cabecera.

## 4. Modelo de datos

| Tabla | Filas (real) | Columnas | Papel |
|---|---|---|---|
| `dim_fecha` | 323 | fecha (date), anio, mes_num, mes (texto "2026-02"), dia_semana_num (1 = lunes), dia_semana ("Lun"…"Dom"), tipo_dia ("Laborable"/"Fin de semana"), festivo (bool) | Dimensión de fechas |
| `hechos_consumo_horario` | 7.752 | fecha, hora (0–23, hora de inicio), kwh, periodo (P1/P2/P3), precio_pvpc_eur_kwh, precio_omie_eur_kwh, coste_pvpc_eur | Hechos |
| `facturas_luz` | 10 | factura ("2026-02"), inicio, fin, dias, kwh_P1, kwh_P2, kwh_P3, kwh_total, potencia_eur, energia_eur, peajes_cargos_eur, contador_eur, impuesto_electrico_eur, iva_eur, iva_pct, total_eur | Resultado |
| `facturas_luz_conceptos` | 60 | factura, fin, concepto, eur | Resultado (formato largo) |
| `facturas_gas` | 5 | factura, inicio, fin, dias, m3, kwh, fijo_eur, energia_eur, cargos_puntuales_eur, iva_eur, total_eur | Resultado |
| `potencias_max` | 20 | fecha, hora (texto), kw_max, periodo, kw_contratada | Hechos |
| `tarifas_escenarios` | 5 | tarifa, eur_anio, ahorro_eur_anio | Resultado |
| `indexada_vs_omie` | 10 | factura, omie_eur_kwh, comercializadora_eur_kwh, margen_eur_kwh | Resultado |
| `gas_tur` | 5 | factura, actual, tur | Resultado |
| `solar_escenarios` | 9 | escenario, instalacion, precio_luz, produccion_kwh, autoconsumo_kwh, autoconsumo_pct, cubre_consumo_pct, coste_eur, ahorro_eur_anio, retorno_anios, van_eur, tir_pct | Resultado |
| `solar_perfil_horario` | 72 | hora, consumo_kwh, produccion_kwh, autoconsumo_kwh, escenario | Resultado |
| `medidas` | 5 | medida, ahorro_eur_anio, inversion_eur, nota, retorno_anios | Resultado |
| `kpis` | 25 | indicador, valor | Resultado (clave-valor) |

**Relaciones (solo estas dos):**
- `dim_fecha[fecha]` 1 → * `hechos_consumo_horario[fecha]`, dirección de filtro única.
- `dim_fecha[fecha]` 1 → * `potencias_max[fecha]`, dirección de filtro única.

El resto de tablas quedan sueltas. Si Power BI crea relaciones automáticas, **bórralas** (Modelo → Administrar relaciones) y deja solo estas dos.

Además:
- Marca `dim_fecha` como tabla de fechas, con la columna `fecha`.
- Ordena `dim_fecha[dia_semana]` por `dim_fecha[dia_semana_num]`.

## 5. Pasos de construcción

### 5.1 Preparar Power BI
1. Archivo → Opciones → Configuración regional: **Español (España)**.
2. Vista → Temas → Examinar temas → `tema_diagnostico.json`.
3. Tamaño de lienzo: 16:9 (1280 × 720).

### 5.2 Cargar los datos (Power Query)
1. Inicio → Transformar datos.
2. Administrar parámetros → Nuevo parámetro:
   - Nombre `RutaDatos`, tipo Texto, obligatorio.
   - Valor: ruta absoluta a `datos_reales\`, **acabada en `\`**.
3. Para cada bloque de `consultas_power_query.m`, en este orden: `fnLeerCsv`, `dim_fecha`, `hechos_consumo_horario`, `facturas_luz`, `facturas_luz_conceptos`, `facturas_gas`, `potencias_max`, `tarifas_escenarios`, `indexada_vs_omie`, `gas_tur`, `solar_escenarios`, `solar_perfil_horario`, `medidas`, `kpis`:
   1. Nueva consulta → Consulta en blanco → Editor avanzado.
   2. Pega el código del bloque, sin la línea de comentario `// ===== … =====`.
   3. Renombra la consulta con el nombre exacto del bloque.
4. El bloque `RutaDatos` del archivo no hace falta pegarlo: ya creaste el parámetro en el paso 2.
5. Comprueba que ninguna columna numérica sale como texto ni con valores ×1000. Las consultas usan la referencia `"en-US"` a propósito: **no la cambies**.
6. Cerrar y aplicar.

### 5.3 Relaciones
Las del apartado 4.

### 5.4 Medidas
1. Inicio → Especificar datos → tabla vacía llamada `_Medidas` → Cargar.
2. Crea las 38 medidas de `medidas.dax` con "Nueva medida" sobre `_Medidas`.
3. Formatos:
   - €: moneda, 0 decimales (salvo €/kWh: 3 decimales).
   - %: porcentaje, 0 decimales.
   - kWh y W: número, 0 decimales (kWh/día: 1 decimal).
4. Borra la columna vacía de `_Medidas`.

### 5.5 Páginas
Ver el apartado 6. Guarda a menudo (Ctrl+S) como `diagnostico_energetico.pbix`.

### 5.6 Validar
Apartado 7: crea una página temporal con una tabla con todas las medidas de control. Compara y luego borra esa página.

### 5.7 Versión de ejemplo
1. Archivo → Guardar como → `diagnostico_energetico_ejemplo.pbix`.
2. Transformar datos → cambia el valor de `RutaDatos` a la carpeta `datos_sinteticos\` → Cerrar y aplicar → Actualizar.
3. Comprueba la columna "sintético" de la tabla de control.
4. Guarda.

### 5.8 Exportar
En cada `.pbix`: Archivo → Exportar → PDF. Además, haz una captura PNG de cada página del de ejemplo en `capturas\01_resumen.png` … `05_autoconsumo.png`.

## 6. Diseño de las páginas
Estilo:
- Fondo blanco.
- Título de página arriba a la izquierda (cuadro de texto, Segoe UI Semibold 20).
- Subtítulo de una línea debajo, en gris.
- Las tarjetas de KPI van en una fila arriba.
- Colores del tema (azul `#2a6f97`, naranja `#f4a259`, verde `#2a9d8f`, rojo `#bc4b51`, gris `#8d99ae`).
- Periodos: P1 rojo, P2 naranja, P3 verde.

Mira `referencia\` para ver el aspecto que debe tener (capturas de la app de Streamlit con los mismos datos).

### Página 1 · Resumen
- **Título:** "Diagnóstico energético de una vivienda".
- **Subtítulo:** "Piso de alquiler · tarifa 2.0TD 3,3 kW · luz y gas".
- **4 tarjetas:** `Luz € al año`, `Gas € al año`, `Consumo kWh/día`, `Ahorro sin inversión €/año` (esta con el valor en verde `#2a9d8f`).
- **Tabla** de `medidas`:
  - Columnas `medida`, `ahorro_eur_anio` (encabezado "Ahorro €/año"), `inversion_eur` ("Inversión €"), `retorno_anios` ("Retorno (años)"), `nota` ("Comentario").
  - Ordenada por `retorno_anios` ascendente.
  - Ancho completo, en la mitad inferior izquierda.
- **Barras horizontales:**
  - Eje Y `medidas[medida]`, eje X `Ahorro medida €/año`, etiquetas de datos activadas.
  - Color: verde si `inversion_eur` = 0 y gris si no (formato condicional por reglas, usando la suma de `inversion_eur`).
- **Cuadro de texto pequeño:** "Las medidas que ahorran kWh se valoran con el precio de la tarifa fija recomendada, para no contar dos veces el ahorro."

### Página 2 · Factura
- **Título:** "La factura". **Subtítulo:** "El precio de la energía se ha multiplicado por 5,5 en el año".
- **Columnas apiladas:**
  - Eje X `facturas_luz_conceptos[factura]`, leyenda `concepto`, valor `Importe concepto €`.
  - Título "Importe de cada factura por concepto".
- **Líneas:**
  - Eje X `facturas_luz[factura]`, valores `Precio energía €/kWh` y `Coste total €/kWh`.
  - Título "Evolución del precio (€/kWh)".
- **Columnas:**
  - Eje X `dim_fecha[mes]`, valor `Potencia máxima kW`.
  - Panel Análisis → línea constante 3,3, etiqueta "Contratada", en rojo discontinuo.
  - Título "Potencia máxima de cada mes".
- **3 tarjetas:** `% Parte fija luz`, `Potencia máxima kW`, `Meses por encima de la contratada`.

### Página 3 · Consumo
- **Título:** "El consumo". **Subtítulo:** "El 38 % de la luz se va en el consumo base".
- **Líneas:**
  - Eje X `dim_fecha[fecha]` (jerarquía desactivada: fecha continua), valor `Consumo kWh`.
  - Título "Consumo diario (kWh)". Añade una línea de tendencia o la media en Análisis.
- **Matriz (mapa de calor):**
  - Filas `dim_fecha[dia_semana]`, columnas `hechos_consumo_horario[hora]`, valores `Consumo Wh medio por hora`.
  - Formato condicional → color de fondo → escala de `#fff7e0` (mín.) a `#bc4b51` (máx.). Color de fuente igual al de fondo, para que se vea solo el color.
  - Título "Consumo medio por hora y día (Wh)".
- **Anillo:** leyenda `hechos_consumo_horario[periodo]`, valor `Consumo kWh`, colores P1/P2/P3 como arriba.
- **2 tarjetas:** `Consumo base W`, `% Consumo base`.
- **2 segmentadores:** `dim_fecha[mes]` (lista desplegable) y `dim_fecha[tipo_dia]` (botones).

### Página 4 · Tarifas
- **Título:** "Las tarifas". **Subtítulo:** "Con los precios de ahora, una tarifa fija ahorraría unos 156 € al año" (con los datos de ejemplo, "unos 191 €").
- **Barras horizontales:**
  - Eje Y `tarifas_escenarios[tarifa]`, eje X `Coste tarifa €/año`, etiquetas activadas.
  - Ordenadas por coste. La barra "Seguir con la indexada actual" en rojo y el resto en azul.
- **Líneas:**
  - Eje X `indexada_vs_omie[factura]`, valores `omie_eur_kwh` ("Mercado OMIE") y `comercializadora_eur_kwh` ("Comercializadora").
  - Título "Tarifa indexada frente al mercado (€/kWh)".
- **Columnas agrupadas:**
  - Eje X `gas_tur[factura]`, valores `actual` ("Tarifa actual") y `tur` ("TUR.1").
  - Título "Gas: tarifa actual frente a la TUR".
- **3 tarjetas:** `KPI umbral tarifa fija` (tarjeta de texto), `Margen comercializadora €/kWh`, `Ahorro gas TUR €`.

### Página 5 · Autoconsumo
- **Título:** "Autoconsumo solar". **Subtítulo:** "Kit de balcón de 800 W y tejado hipotético de 1,5 kWp (supuestos)".
- **2 segmentadores** de `solar_escenarios`:
  - `instalacion` y `precio_luz`, ambos en **selección única**.
  - Valores por defecto: "Kit de balcón 800 W, orientación sur" y "Precio actual".
- **4 tarjetas:** `Solar producción kWh`, `Solar autoconsumo %`, `Solar ahorro €/año`, `Solar retorno años`.
- **Gráfico de áreas:**
  - Eje X `solar_perfil_horario[hora]`, valores `produccion_kwh` (amarillo `#ffd166`), `autoconsumo_kwh` (verde) y `consumo_kwh` (azul).
  - Segmentador propio de `solar_perfil_horario[escenario]` en selección única, valor por defecto `balcon_sur`.
  - Título "Día medio: producción frente a consumo (kWh por hora)".
- **Cuadro de texto:** "Producción: PVGIS, año tipo 2023, Madrid. Costes orientativos: 800 € el kit de balcón y 2.700 € el tejado. No es una auditoría energética oficial."

## 7. Tabla de control
Con todos los filtros quitados, cada medida debe dar estos valores (tolerancia ±0,5 %):

| Medida | Real | Sintético |
|---|---|---|
| Consumo kWh | 1.554,0 | 1.929,3 |
| Días con datos | 323 | 323 |
| Consumo kWh/día | 4,81 | 5,97 |
| Consumo P1 kWh | 360,8 | 444,0 |
| Consumo P3 kWh | 710,5 | 885,1 |
| Consumo base W | 77 | 77 |
| % Consumo base | 38 % | 31 % |
| Coste PVPC energía € | 262,40 | 324,38 |
| Precio OMIE ponderado €/kWh | 0,110 | 0,108 |
| Total luz € | 421,07 | 495,12 |
| kWh facturados | 1.429 | 1.768 |
| Luz € al año | 521 | 613 |
| % Parte fija luz | 25 % | 21 % |
| Total gas € | 127,04 | 145,95 |
| Gas € al año | 157 | 183 |
| Potencia máxima kW | 3,56 | 3,33 |
| Meses por encima de la contratada | 2 | 1 |
| Ahorro sin inversión €/año | 186 | 236 |
| Margen comercializadora €/kWh | 0,046 | 0,047 |
| Ahorro gas TUR € | 11,06 | 17,91 |

Si una medida no cuadra:
1. Revisa que la columna sea numérica (no texto) y que la consulta use `"en-US"`.
2. Revisa que no haya filtros activos en la página ni relaciones de más.
3. Si sigue sin cuadrar, anótalo en el informe final con el valor obtenido. **No ajustes la medida para forzar el número.**

## 8. Problemas conocidos y soluciones
| Síntoma | Causa | Solución |
|---|---|---|
| "No se encontró el archivo" | `RutaDatos` sin `\` final o ruta incorrecta | Corregir el parámetro y actualizar |
| Números enormes o como texto | Se tiparon con la configuración regional española | Volver a pegar el bloque M tal cual (usa `"en-US"`) |
| `fnLeerCsv` no reconocida | Se creó después de las tablas o con otro nombre | Crearla primero, con ese nombre exacto |
| Días de la semana en orden alfabético | Falta ordenar por columna | `dia_semana` → Ordenar por `dia_semana_num` |
| La matriz no se colorea | Formato condicional sobre otro campo | Color de fondo sobre `Consumo Wh medio por hora` |
| Medidas solares suman los 9 escenarios | Segmentadores sin selección única | Activar "Selección única" en los dos segmentadores |
| `KPI umbral tarifa fija` en blanco | La fila `umbral_fija_eur_kwh` no existe en `kpis` | Revisar que `kpis` se cargó con 25 filas |
| El 25/10 tiene dos horas "2" | Cambio de hora de octubre (normal) | No hacer nada: es correcto |

## 9. Informe final para el autor (al terminar)
Responde con:
1. Rutas de los 2 `.pbix`, los 2 PDF y las 5 capturas.
2. La tabla de control con los valores obtenidos (real y sintético) y ✅/❌.
3. Cualquier paso que no pudiste completar y por qué.
4. Sugerencias de mejora visual (opcional, máximo 3).
