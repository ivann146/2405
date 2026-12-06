# 🤖📈 Asistente de inversión con IA (Bolsa Mexicana)

Un asistente que **lee noticias**, usa un **modelo de inteligencia artificial gratuito y local** para
juzgar si cada noticia **beneficia o perjudica** a una acción, y **opera solo con dinero ficticio**
para medir si de verdad acierta.

> ⚠️ **Proyecto educativo.** Todo es una simulación con dinero falso. No es una recomendación de inversión.

## ¿Cómo funciona?

Cada día hábil, después del cierre de la Bolsa:

1. **📰 Lee noticias** de Google Noticias (español de México) sobre las 36 emisoras del IPC y sobre la economía en general (Bolsa, Banxico, peso-dólar).
2. **🧠 La IA juzga cada noticia** con un criterio fijo (archivo `src/analizador.py`):

   | Calificación | Significado | Ejemplos |
   |:---:|---|---|
   | **+2** | Muy positiva | Resultados muy arriba de lo esperado, adquisición grande, mejora de calificación |
   | **+1** | Positiva | Crecen ventas, expansión, nuevo producto |
   | **0** | Neutral | Noticia informativa o que no es de esta empresa |
   | **−1** | Negativa | Utilidades menores, costos más altos, regulación desfavorable |
   | **−2** | Muy negativa | Fraude, multa grande, pérdidas fuertes, rebaja de calificación |

   Además da su **confianza** (0 a 1), el **horizonte** (días, semanas o meses) y **una frase explicando por qué**.
3. **📊 Calcula una puntuación por emisora:** el promedio de sus noticias recientes, donde las noticias más viejas y las de menor confianza pesan menos. El efecto de una noticia se reduce a la mitad cada 3 días.
4. **💵 Opera con dinero ficticio** ($1,000,000 MXN por cartera, comisión de 0.25% + IVA):
   - **Compra** las emisoras con puntuación ≥ +0.5, como máximo 6 y como máximo 25% en cada una.
   - **Vende** si la puntuación baja de −0.5.
5. **📝 Escribe un reporte** en `reportes/ULTIMO.md`: qué compró, qué vendió y **las noticias que lo motivaron**.

### Dos revisiones al día

| Hora (Ciudad de México) | Qué pasa |
|---|---|
| 🌅 **7:17**, antes de que abra la Bolsa | Lee y califica las noticias de la noche. La cartera de la IA y la de Wall Street + macro dejan **órdenes pendientes** (todavía no existe el precio del día). Solo cuentan noticias publicadas antes de las 8:30, aunque la corrida se retrase. Reporte: `reportes/manana_AAAA-MM-DD.md`. |
| 🔔 **8:30** | Abre la Bolsa. |
| ⚡ **9:37 a 14:37, cada hora** | Ejecuta las órdenes de la mañana al **precio de apertura**, lee noticias nuevas y aplica las **reglas de emergencia** de la cartera de la IA (ver abajo). Bitácora: `reportes/intradia_AAAA-MM-DD.md`. |
| 🌆 **17:17**, después del cierre | 1) Ejecuta las órdenes de la mañana con el **precio de apertura real** del día (motivo marcado con 🌅). 2) Lee las noticias del día. 3) La IA, los controles y el machine learning deciden y operan con el **precio de cierre**. |

`macro` solo decide en la mañana (mira a Wall Street antes de abrir). `ml` se reentrena y decide cada 5 días hábiles en la tarde. Los controles (`momentum` e `indice`) operan en la tarde.

### ⚡ Reglas de emergencia (solo la cartera de la IA)

Los precios cambian todo el día. Para no esperar hasta la tarde cuando algo grave pasa, cada hora con la Bolsa abierta:

| Regla | Qué hace |
|---|---|
| 🚨 Noticia urgente muy negativa (−2, confianza ≥ 0.7, últimas 3 h) de una acción que tiene | **Vende** de inmediato |
| 🛑 Stop-loss del día: la acción cae más de **5%** respecto al cierre de ayer | **Vende** |
| 🛑 Stop-loss de compra: cae más de **8%** respecto a lo que pagó | **Vende** |
| 💥 Noticia urgente muy positiva (+2, confianza ≥ 0.7) y la puntuación de noticias pasa el umbral | **Compra** con el efectivo libre |

Tras una venta de emergencia, la IA no puede recomprar esa emisora durante 5 días (`estado/bloqueos.json`), para no vender y comprar en círculos. Estas operaciones se marcan con ⚡ y la hora.

**Límites honestos:** Yahoo da los precios de la BMV con ~15 minutos de retraso y GitHub puede retrasar las corridas varios minutos. Ante una noticia fuerte el precio se mueve en segundos, así que estas reglas **no** sirven para ganarle en velocidad al mercado, sino para **limitar pérdidas**. Como solo la cartera de la IA las usa, la comparación con las demás dirá si ayudan o estorban.

### Las 6 carteras compiten (cada una con $1,000,000 ficticios)

| Cartera | Qué hace | Para qué |
|---|---|---|
| `noticias_ia` | Decide con las noticias analizadas por la IA | **La estrategia principal** |
| `macro` | 🌎 **Wall Street + macro**: futuros del S&P 500 en la noche, VIX (miedo) y tendencia del dólar | Ver si la economía y EE.UU. ayudan a pronosticar |
| `ml` | 🧠 **Machine learning**: un modelo entrenado con 3 años de precios estima la probabilidad de que cada acción le gane al IPC en 5 días | Ver si los patrones de precios sirven |
| `ml_noticias` | 🧠🤖 **Machine learning + noticias**: la probabilidad del modelo + 3 puntos por cada punto de noticias, con veto | Ver si las noticias le agregan algo al modelo |
| `momentum` | Compra lo que más subió en 60 días, sin leer noticias | Control: ¿las noticias aportan algo? |
| `indice` | Compra todas las emisoras por igual | Control: ¿alguien le gana al mercado? |

Si con el tiempo una estrategia no le gana a `indice`, no está ayudando.

#### Reglas de la cartera Wall Street + macro (`src/macro.py`)

1. **¿Cuánto invertir?** Si los futuros del S&P 500 caen más de 1% en la noche **o** el VIX está arriba de 30, invierte solo el 50%; si pasan las dos cosas, el 25%. Si no, el 100%.
2. **¿En qué tipo de empresas?** Si el dólar subió más de 1% en 20 días (peso débil) → **exportadoras** (ganan en dólares: Cemex, Grupo México, aeropuertos...). Si bajó más de 1% → **domésticas**. Si no, todas.
3. **¿Cuáles?** Dentro del grupo, las 6 que mejor le han ido contra el IPC en 20 días.

#### Cartera de machine learning (`src/ml.py`)

- Modelo: *Gradient Boosting* de scikit-learn. Variables: rendimientos de 1, 5, 20 y 60 días, volatilidad, RSI, distancia a los promedios de 50 y 200 días, si es exportadora, y del mercado: IPC, S&P 500, dólar y VIX.
- Compra hasta 6 emisoras con probabilidad ≥ 55%, con pesos iguales (el resto queda en efectivo).
- **Machine learning + noticias** (`ml_noticias`): probabilidad final = probabilidad del modelo + **0.03 × puntuación de noticias** (la puntuación va de −2 a +2, así que mueve hasta ±6 puntos). Si las noticias son de **−1 o menos**, no compra (veto). Usa las probabilidades del último entrenamiento y las noticias de cada día, así que puede cambiar diario. Los pesos se fijaron **antes** de ver resultados y no se deben ajustar según cómo le vaya (sería engañarse). La pestaña *🧠🤖 ML vs. noticias* de la interfaz compara las tres versiones y muestra quién tuvo razón cuando no estaban de acuerdo.
- **Honestidad:** cada vez que se reentrena, se evalúa con los últimos 6 meses que **no vio** al entrenar. Esas métricas se guardan en `datos/ml_metricas.csv` y se ven en la interfaz (*¿La IA acierta?*). En la primera prueba dio **~50% de exactitud (como el azar)**: predecir la bolsa con precios es muy difícil, y por eso compite contra los controles.

## Estructura

```
asistente_inversion/
├── src/
│   ├── config.py        ← parámetros: emisoras, capital, umbrales, modelo de IA
│   ├── noticias.py      ← lee Google Noticias
│   ├── analizador.py    ← el criterio de la IA (y un respaldo por palabras clave)
│   ├── estrategias.py   ← cómo se decide qué comprar (noticias, momentum, índice)
│   ├── macro.py         ← cartera Wall Street + macro
│   ├── ml.py            ← cartera de machine learning
│   ├── cartera.py       ← simulación de compras y ventas con comisiones
│   ├── precios.py       ← precios de Yahoo Finance
│   ├── ejecutar_dia.py  ← corre todo el proceso
│   ├── simulacion.py    ← repite la simulación día por día (laboratorio y datos de ejemplo)
│   ├── metricas.py      ← rendimiento, riesgo y % de aciertos
│   └── generar_demo.py  ← crea datos de ejemplo
├── app.py       ← interfaz gráfica (Streamlit)
├── demo/        ← datos de ejemplo para la interfaz
├── datos/       ← noticias evaluadas, operaciones, historial y precios (CSV)
├── estado/      ← lo que tiene cada cartera hoy (JSON)
└── reportes/    ← reporte diario en Markdown
```

## Ejecutarlo en tu computadora

1. Instala [Python 3.12+](https://www.python.org/) y [Ollama](https://ollama.com/download).
2. Descarga el modelo de IA (unos 2 GB, una sola vez):

   ```bash
   ollama pull qwen2.5:3b
   ```

3. Instala las dependencias y ejecuta:

   ```bash
   cd asistente_inversion
   pip install -r requirements.txt
   python src/ejecutar_dia.py
   ```

**Prueba rápida sin modelo de IA** (usa palabras clave, con solo 5 emisoras):

```bash
python src/ejecutar_dia.py --analizador reglas --limite 5
```

Si tu computadora tiene más memoria, puedes usar un modelo más grande y preciso (por ejemplo `qwen2.5:7b`): cambia `OLLAMA_MODELO` en `src/config.py`.

## 🖥️ Interfaz gráfica

![Panel principal](docs/panel.png)

```bash
streamlit run app.py
```

Se abre en el navegador, en `http://localhost:8501`. Tiene 6 secciones:

| Sección | Qué muestra |
|---|---|
| 🏠 **Panel principal** | Valor de cada cartera, la "carrera" entre carteras contra el IPC y el semáforo del ánimo del mercado |
| 📰 **Termómetro de noticias** | Mapa de calor de las 36 emisoras (verde a rojo) y tabla de noticias con la calificación y la razón de la IA, con filtros |
| 💼 **Cartera** | Qué tiene cada cartera (pastel y tabla con ganancia por acción) y **por qué la IA compró cada una** |
| 🔁 **Operaciones** | Gráfica de precio con ▲ compras y ▼ ventas, e historial completo de operaciones |
| 🎯 **¿La IA acierta?** | % de aciertos de la IA contra el IPC, aciertos por calificación, sus peores errores y el riesgo de cada cartera |
| ⚙️ **Laboratorio** | Cambiar las reglas (umbrales, número de emisoras, comisión) y ver qué habría pasado, o escribir un titular para que la IA lo califique |

![Termómetro de noticias](docs/termometro.png)

### Datos de ejemplo
Mientras se juntan datos reales, la interfaz puede mostrar **datos de ejemplo** (carpeta `demo/`). Para regenerarlos:

```bash
python src/generar_demo.py
```

Usan **precios reales**, pero **noticias inventadas** que a propósito "adivinan" el movimiento futuro de la acción el 58% de las veces. Sirven para ver cómo luce la interfaz; **sus resultados no prueban nada** sobre si la estrategia funciona. Cuando haya datos reales, la barra lateral deja elegir entre "Datos reales" y "Datos de ejemplo".

## Ejecución automática (GitHub Actions)

El archivo `.github/workflows/asistente_diario.yml` corre el asistente **cada día hábil a las 7:17 y a las 17:17 (hora de la Ciudad de México)** en los servidores gratuitos de GitHub. Instala Ollama, descarga el modelo, corre la simulación y guarda los resultados en el repositorio.

- GitHub solo ejecuta las tareas programadas desde la rama principal (`main`), y a veces las inicia con algunos minutos de retraso.
- También se puede correr a mano: pestaña **Actions** → *Asistente de inversión* → **Run workflow**, eligiendo `cierre` o `manana`.
- En repositorios públicos, GitHub Actions es gratis y sin límite de minutos.

Para correr la revisión de la mañana en tu computadora:

```bash
python src/ejecutar_dia.py --modo manana
```

## 🎲 ¿Suerte o habilidad?

En pocas semanas cualquier cartera puede ir ganando por pura suerte. La sección **🎲 ¿Suerte o habilidad?** compara cada estrategia contra el Índice (o el IPC):

- Arma 5,000 "historias alternativas" mezclando al azar bloques de 5 días reales (*bootstrap por bloques*) y cuenta en cuántas la cartera sigue ganando: esa es la **confianza**.
- ✅ *"Difícil que sea solo suerte"* exige **99%** de confianza y al menos 60 días. Es más estricto que el 95% habitual porque compiten 5 estrategias: con 95% habría casi 1 en 4 de probabilidad de que alguna pareciera buena por azar.
- Estima cuántos días más harían falta para que la ventaja fuera clara, si se mantuviera igual.
- En una prueba con 200 carteras sin ventaja real, un 2.5% salió marcado como ✅: el método no es perfecto, pero filtra la mayor parte de la suerte.

## 🩺 Estado del sistema

Cada corrida automática (o su falla) queda registrada en `datos/corridas.csv`: hora, tipo, si terminó bien, noticias analizadas, búsquedas con error y operaciones. Si falla un paso de GitHub **antes** del programa (por ejemplo, instalar la IA), el flujo también lo registra.

La sección **🩺 Estado del sistema** de la interfaz usa esa bitácora para mostrar un semáforo por tipo de corrida:

- 🟢 Corrió bien a su hora.
- 🟡 Corrió, pero con problemas (muchas búsquedas de noticias fallaron, o la IA no estuvo disponible y se usaron palabras clave).
- 🔴 Falló, o debió correr y no hay registro (se da un margen porque GitHub a veces retrasa las corridas).

Si hay algo en rojo o amarillo, el panel principal muestra un aviso.

## Limitaciones conocidas

- Solo lee **títulos y resúmenes** de las noticias, no el artículo completo.
- El modelo de 3B parámetros es pequeño: entiende bien el español, pero a veces se equivoca. El reporte muestra su razonamiento para que lo puedas revisar.
- Las operaciones usan el **precio de cierre del día**; en la vida real habría pequeñas diferencias de precio.
- La lista de emisoras se debe **revisar contra la composición oficial del IPC**, que cambia con el tiempo.
- Las reglas de emergencia no se pueden simular hacia atrás (no hay historia gratuita de precios cada 15 minutos), así que solo se ven en los datos reales.
- El laboratorio de la interfaz y los datos de ejemplo simulan solo la revisión de la tarde, no la de la mañana (en los datos de ejemplo, la cartera macro usa el S&P 500 del día en lugar de los futuros de la noche).
- Las carteras `macro` y `ml` se agregaron después: en los datos reales empiezan en una fecha posterior a las demás.
- Pocas semanas de resultados no prueban nada: hacen falta **varios meses** para saber si la IA realmente agrega valor.
