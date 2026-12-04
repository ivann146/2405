# Investigación previa: ¿Existe ventaja cuántica en la Bolsa Mexicana?

*Reporte de estado del arte, novedad y plan de trabajo. Diciembre 2026.*

> **Aviso:** este reporte se basa en búsquedas web hechas el 4 de diciembre de 2026.
> No sustituye una revisión sistemática completa: antes de enviar el paper, repite
> la búsqueda de novedad (sección 2.4) en Google Scholar, arXiv y Semantic Scholar.

---

## 1. Resumen ejecutivo

| Pregunta | Respuesta corta |
|---|---|
| ¿Alguien ha evaluado algoritmos cuánticos con datos de la Bolsa Mexicana (BMV/IPC)? | **No encontramos ningún trabajo.** Tampoco con Chile ni Colombia. Con Brasil solo hay un tutorial, no una evaluación. |
| ¿Seríamos los primeros en "desmentir" la ventaja cuántica en finanzas? | **No.** Desde 2025-2026 hay una ola de trabajos críticos (China, Rusia, Turquía, EE.UU.). |
| Entonces, ¿hay hueco? | **Sí, pero hay que construirlo bien.** "Lo mismo pero en México" sola no basta para un buen congreso. La novedad debe combinar: (1) primer estudio en México y Latinoamérica, (2) ambos problemas (portafolios y predicción) bajo un mismo protocolo justo, (3) simulación ideal, con ruido y hardware real de IBM, y (4) un análisis de *por qué* gana o pierde lo cuántico. |
| ¿Es viable solo con software? | **Sí.** Todo es gratuito: Qiskit, PennyLane, datos de Yahoo Finance y 10 minutos gratis de hardware real de IBM cada 28 días. |
| ¿A dónde enviarlo? | **Meta principal:** IEEE Quantum Week (QCE 2027). Si sigue el patrón de años anteriores, la fecha límite del resumen sería a **principios de abril de 2027**, lo que deja unas 17 semanas. **Respaldo:** MICAI 2027 (otoño), COMIA y preprint en arXiv. |

---

## 2. Estado del arte: ¿qué ya existe?

### 2.1 Trabajos que dicen que lo cuántico funciona (los que vamos a poner a prueba)

| Trabajo | Qué afirma | Mercado |
|---|---|---|
| [Ahmad et al. 2026 – Quantum vs. Classical ML: Benchmark for Financial Prediction](https://arxiv.org/html/2601.03802v1) | Las redes híbridas cuánticas ganan +4.9 de AUC en la acción turca KCHOL. Usan solo 3 indicadores técnicos (RSI-14, %K-14 y media de %K). | EE.UU. y Turquía |
| [HQNN-FSP (2025)](https://arxiv.org/pdf/2503.15403) | Red híbrida cuántico-clásica para regresión de precios. | Varios |
| [QADQN (2024)](https://arxiv.org/pdf/2408.03088) | Q-learning con atención cuántica para trading. | EE.UU. |
| [Quantum reservoir computing (EPJ QT 2026)](https://link.springer.com/article/10.1140/epjqt/s40507-026-00563-2) | Pronóstico de acciones tecnológicas con reservorios cuánticos. | Tecnológicas |
| Afirmación de HSBC e IBM (2025) | +34% de predicción en trading de bonos. Fue criticada porque la ventaja desaparece al simular clásicamente ([crítica](https://www.goodreads.com/author_blog_posts/26107179-hsbc-unleashes-yet-another-qombie-a-zombie-claim-of-quantum-advantage)). | Bonos europeos |

### 2.2 Trabajos críticos (nuestros "aliados" metodológicos)

| Trabajo | Hallazgo | Mercado |
|---|---|---|
| [Shen 2026 – Quantum Kernels and the Cross-Section of Stock Returns](https://arxiv.org/pdf/2607.20168) | **Es nuestro modelo a seguir.** Con comparación justa, los kernels cuánticos empatan con modelos lineales pero nunca los superan. Propone 4 estándares (ver sección 4). | China (acciones A) |
| [Chuklanov 2026 – Empirical De-Quantization ... Emerging Equity Market](https://arxiv.org/abs/2611.33942) ([código](https://github.com/alpha7en/QCML_Emerging_Market)) | Ningún componente "cuántico" supera a controles clásicos equivalentes. **Es el más parecido a nuestra idea**, publicado el 25 de noviembre de 2026. | **Rusia** (bolsa de Moscú) |
| [Stopfer y Wagner 2025 – Quantum Portfolio Optimization: An Extensive Benchmark](https://arxiv.org/pdf/2509.17876) | Con 250 instancias de hasta 1,000 activos, una heurística clásica supera a los métodos cuánticos. | EE.UU. y Europa |
| [Trained, Frozen, or Absent (2026)](https://arxiv.org/pdf/2611.10801) | Una auto-auditoría: su propia ventaja de Sharpe de +72% desaparece con controles. En 2,107 estudios, solo 1 fue crítico con sus propios resultados. | EE.UU. |
| [Re-evaluación de ventaja en tiempo de ejecución (2025)](https://arxiv.org/abs/2510.06337v1) | La supuesta ventaja en tiempo de cómputo no resiste un benchmarking riguroso. | — |
| [Benchmarking Quantum Solvers in Noisy Simulations (2025)](https://arxiv.org/html/2508.21123v1) | Evalúa solvers de portafolios con ruido simulado. | — |

### 2.3 Teoría que explica *por qué* falla lo cuántico (la necesitas para la discusión)

- **Concentración exponencial de kernels cuánticos** ([Thanasilp et al., Nature Communications 2024](https://arxiv.org/html/2208.11060v2)): al aumentar los qubits, los valores del kernel se vuelven casi iguales y el modelo deja de generalizar. Hay cuatro causas: expresividad del *embedding*, mediciones globales, entrelazamiento y **ruido**.
- **Ajuste de ancho de banda** ([2025](https://arxiv.org/pdf/2503.05602v3)): reescalar los datos reduce la concentración, pero entonces el kernel cuántico se vuelve sustituible por uno clásico.
- **Descuantización** ([kernels tensoriales entrelazados](https://arxiv.org/pdf/2503.20683)): muchos kernels cuánticos se pueden imitar con métodos clásicos como *random Fourier features* o redes tensoriales.
- **QAOA en portafolios** ([comparación de algoritmos](https://arxiv.org/pdf/2410.16265)): QAOA tiene sesgos en el operador de mezcla cuando hay restricciones, como fijar el número de activos.

### 2.4 Búsqueda de novedad en Latinoamérica y México

| Búsqueda | Resultado |
|---|---|
| "computación cuántica" + "Bolsa Mexicana de Valores" | Nada académico, solo noticias de ETFs. |
| Quantum ML + Mexico / IPC / Latin America | Nada. Lo más cercano es Turquía y Rusia. |
| Quantum portfolio + Brasil / Chile / Colombia / México | Nada, salvo un [tutorial en portugués con la bolsa de Brasil](https://ar5iv.labs.arxiv.org/html/2208.04382). |

**Repite estas búsquedas antes de enviar el paper:**
- Google Scholar: `"quantum" "Bolsa Mexicana"`, `"QAOA" "IPC" Mexico`, `"quantum kernel" "Mexican stock"`, `"cuántico" "BMV"`
- arXiv: `quantum AND (Mexico OR Mexican OR BMV OR IPC) AND (portfolio OR stock)`
- Revisa también las referencias de Chuklanov 2026 y de Shen 2026.

### 2.5 Veredicto sobre la novedad

- ✅ **Primer estudio con la BMV y con Latinoamérica:** muy probable.
- ⚠️ **"Desmentir la ventaja cuántica":** ya no es nuevo por sí solo. Rusia, China y Turquía ya están cubiertos.
- ✅ **Lo que casi nadie hace junto:**
  1. **Ambos problemas** (optimización de portafolios y predicción) bajo **un mismo protocolo justo**. Los trabajos anteriores hacen solo uno.
  2. **Escalera de ruido:** simulador ideal, simulador con ruido y **hardware real** (IBM `ibm_kingston`, Heron r2). Los trabajos críticos casi siempre se quedan en simulación.
  3. **Universo realista:** el IPC tiene unas 35 emisoras. Es de los pocos índices de referencia donde una fracción grande del mercado real cabe en el número de qubits disponible. Es un argumento natural para justificar el tamaño del experimento.
  4. **Diagnóstico de concentración del kernel** medido en datos financieros reales. Según la búsqueda, casi nadie lo ha probado en finanzas.
  5. **Variables propias de México,** como el tipo de cambio USD/MXN y la baja liquidez de algunas emisoras.

**Contribución propuesta (para el abstract):**
> *Presentamos la primera evaluación de algoritmos cuánticos para optimización de portafolios y predicción de rendimientos en el mercado mexicano (S&P/BMV IPC), bajo un protocolo de comparación justa que incluye controles de intercambio de kernel, presupuestos de ajuste igualados, validación walk-forward y ejecución en simulación ideal, con ruido y hardware cuántico real.*

---

## 3. Lo que necesitas saber (temario de estudio)

### 3.1 Computación cuántica (semanas 1-3)
1. Qubits, superposición, compuertas, circuitos y medición.
2. **Circuitos variacionales** (VQC) y *barren plateaus*.
3. **QUBO / Ising:** cómo convertir un problema de optimización a qubits.
4. **QAOA** y **VQE**.
5. **Kernels cuánticos:** *fidelity kernel* y *projected kernel*, y el problema de la concentración.
6. Ruido en hardware NISQ, *transpilation* y mitigación básica de errores.

**Recursos:** el curso gratuito de [IBM Quantum Learning](https://quantum.cloud.ibm.com/learning), los tutoriales de PennyLane (*quantum kernels*, *variational classifier*) y el libro *Quantum Computation and Quantum Information* de Nielsen y Chuang (capítulos 1, 2 y 4).

### 3.2 Finanzas cuantitativas (semana 2-3, en paralelo)
1. Rendimientos logarítmicos, volatilidad y covarianza.
2. **Teoría de Markowitz** (media-varianza) y portafolios con restricción de cardinalidad (elegir K activos).
3. **Ratio de Sharpe**, *drawdown* y costos de transacción.
4. Indicadores técnicos: RSI, estocástico (%K), medias móviles y momentum.

### 3.3 Metodología experimental (lo que más te van a revisar)
1. **Validación walk-forward:** nunca entrenar con el futuro.
2. **Sesgo de supervivencia y *look-ahead bias*.**
3. **Comparaciones múltiples:** corrección de Holm o Bonferroni, *bootstrap* y la prueba de Diebold-Mariano para pronósticos.
4. **Presupuesto igualado** de hiperparámetros, por ejemplo con Optuna y el mismo número de pruebas para todos los modelos.

---

## 4. Cómo hacerlo: el protocolo

### 4.1 Los 4 estándares de Shen (2026) que vamos a adoptar
1. **Control de intercambio de kernel:** mismos datos, mismo solver y mismo ajuste. Solo cambia el kernel (cuántico o RBF).
2. **Comparación con presupuesto igualado:** mismo número de pruebas de hiperparámetros.
3. **Universos *point-in-time*:** usar las emisoras que estaban en el IPC *en cada fecha*, no las de hoy.
4. **Inferencia robusta a comparaciones múltiples.**

**Lo que agregamos nosotros:**
5. **Escalera de ruido:** ideal, con ruido simulado (modelo de `ibm_kingston`) y hardware real.
6. **Diagnóstico de concentración:** medir la varianza de los valores del kernel conforme aumentan los qubits.
7. **Costos de transacción realistas** para la BMV.

### 4.2 Datos
| Dato | Fuente | Nota |
|---|---|---|
| Precios diarios de las emisoras | `yfinance`, con tickers terminados en `.MX` (por ejemplo `WALMEX.MX`, `AMXB.MX`, `GFNORTEO.MX`) | Gratis. Hay que verificar los huecos y las emisoras que ya dejaron de cotizar. |
| Nivel del índice IPC | `yfinance`, con el ticker `^MXX` | |
| Composición histórica del IPC | [BMV – Información especial](https://bmv.com.mx/en/markets/special-information) (archivos de rebalanceo desde ~2016) y la [metodología S&P/BMV](https://www.spglobal.com/spdji/en/documents/methodologies/methodology-sp-bmv-indices-detail.pdf) | Necesaria para el estándar 3. También se puede pedir a indices@grupobmv.com.mx. |
| Tipo de cambio USD/MXN | `yfinance`, con el ticker `MXN=X`, o Banxico SIE | Variable propia de México. |
| Periodo | 2016–2026 | Incluye COVID-2020 como periodo de estrés. |

### 4.3 Experimento A: optimización de portafolios
- **Problema:** elegir K de N emisoras para minimizar `riesgo − q·rendimiento` (formulación QUBO).
- **Tamaños:** N = 8, 12, 16 y 20 en simulador por vector de estado. Para N ≈ 30-35 se puede usar el simulador MPS de `qiskit-aer` o hardware real.
- **Cuánticos:** QAOA (con p = 1, 2 y 3), VQE y, opcionalmente, una variante con mezclador XY que respeta la cardinalidad.
- **Clásicos:** solución exacta (MIQP con CVXPY + SCIP, o fuerza bruta si N ≤ 20), *simulated annealing* y una heurística *greedy*.
- **Métricas:** razón de aproximación al óptimo, probabilidad de encontrar el óptimo, Sharpe fuera de muestra con rebalanceo mensual y tiempo total.

### 4.4 Experimento B: predicción de dirección
- **Tarea:** ¿la emisora supera la mediana del IPC la siguiente semana? Es una clasificación transversal.
- **Variables:** RSI-14, %K-14, momentum 1/4/12 semanas, volatilidad, volumen y USD/MXN. Se reducen a 4-8 dimensiones con PCA para que quepan en qubits.
- **Cuánticos:** QSVM con *fidelity kernel*, *projected quantum kernel* y VQC.
- **Clásicos:** SVM con RBF (control directo del intercambio de kernel), regresión logística, Random Forest, XGBoost y *random Fourier features* (control de descuantización).
- **Métricas:** AUC, accuracy, coeficiente de información (IC) y Sharpe de una estrategia long-short con costos.
- **Estadística:** *bootstrap* por bloques y corrección de Holm entre todos los pares de modelos.

### 4.5 Herramientas y advertencias técnicas
| Herramienta | Uso | Advertencia |
|---|---|---|
| **Qiskit 2.x** (estable: 2.6.1, octubre 2026) | Circuitos y QAOA | Los tutoriales viejos usan primitivas V1 y `qiskit.algorithms`, que ya fueron removidos. Hay que usar **primitivas V2**. Ver [guía de migración de QAOA a Qiskit 2.x](https://arxiv.org/abs/2512.08245v1). |
| `qiskit-optimization` | Formular el QUBO | QAOA y VQE se movieron aquí desde `qiskit-algorithms` ([notas de versión](https://qiskit-community.github.io/qiskit-optimization/release_notes.html)). |
| `qiskit-finance` | — | **Evítalo.** Su última versión (0.4.1) es probablemente de 2024 y no se confirmó que funcione con Qiskit 2. Construye la matriz QUBO tú mismo, que son pocas líneas. |
| `qiskit-aer` | Simulación ideal, con ruido y MPS | |
| `qiskit-ibm-runtime` | Hardware real | El plan Open da **10 minutos gratis cada 28 días** e incluye `ibm_kingston` (Heron r2). En 2026 hubo una promoción de +180 minutos ([detalles](https://www.ibm.com/quantum/blog/open-plan-updates)). **Úsalo solo para las corridas finales.** |
| **PennyLane** | Kernels cuánticos y VQC | Más sencillo que Qiskit para machine learning cuántico. |
| `scikit-learn`, `xgboost`, `optuna` | Modelos clásicos y ajuste igualado | |
| `cvxpy` + `pyscipopt` | Óptimo exacto de portafolios | |
| `yfinance`, `pandas` | Datos | |

---

## 5. Cronograma hacia IEEE QCE 2027 (~17 semanas)

> La fecha de QCE 2027 todavía no está publicada. En 2026 el resumen se entregó el 6 de abril y el paper completo el 13 de abril ([QCE26](https://qce.quantum.ieee.org/2026/submission-deadlines/)). Revisa qce.quantum.ieee.org a partir de enero.

| Semanas | Fechas aprox. | Actividad | Entregable |
|---|---|---|---|
| 1-3 | 4 dic – 24 dic | Estudio (sección 3) y leer a fondo Shen 2026 y Chuklanov 2026 | Notas y repo configurado |
| 4-5 | 25 dic – 7 ene | Datos: descarga, limpieza y universo *point-in-time* | `data/` y un notebook de exploración |
| 6-7 | 8 ene – 21 ene | Métodos clásicos de comparación (A y B) | Resultados clásicos |
| 8-10 | 22 ene – 11 feb | Experimento A: QAOA y VQE en simulador | Tablas de razón de aproximación |
| 11-13 | 12 feb – 4 mar | Experimento B: kernels cuánticos y VQC, más diagnóstico de concentración | Tablas de AUC e IC |
| 14 | 5 mar – 11 mar | Corridas con ruido y en hardware real de IBM | Resultados de la escalera de ruido |
| 15-16 | 12 mar – 25 mar | Estadística, gráficas y redacción | Borrador completo |
| 17 | 26 mar – ~6 abr | Revisión con asesor, preprint en arXiv y envío | **Envío a QCE** |

**Plan B:** si no llegas a QCE, envía a **MICAI 2027** (otoño de 2027, [micai.org](https://micai.org/calls/)) o a COMIA. La revista *Quantum Machine Intelligence* (Springer) no tiene fecha límite.

---

## 6. Estructura del paper (formato IEEE, 6-10 páginas)

1. **Introducción:** el auge de las afirmaciones de ventaja, los mercados emergentes sin evaluar y nuestras 4 contribuciones.
2. **Trabajo relacionado:** las tablas 2.1 a 2.3 resumidas.
3. **Datos:** la BMV, el universo *point-in-time* y las variables.
4. **Metodología:** el protocolo justo de la sección 4.1 y los experimentos A y B.
5. **Resultados:** A (portafolios), B (predicción) y la escalera de ruido.
6. **Discusión:** concentración del kernel, cuándo empata lo cuántico, qué significa para mercados emergentes y amenazas a la validez.
7. **Conclusión** y código abierto en GitHub (los revisores lo valoran mucho).

---

## 7. Riesgos y cómo mitigarlos

| Riesgo | Mitigación |
|---|---|
| Que alguien publique lo mismo con México antes que nosotros | Subir el preprint a arXiv apenas haya resultados sólidos. Repetir la búsqueda de novedad cada mes. |
| Que el revisor diga "solo es otro mercado" | Enfatizar las contribuciones 2-5 de la sección 2.5, no solo "México". |
| Que se acaben los minutos de IBM | Diseñar pocas corridas en hardware real (por ejemplo, QAOA con N = 8 y 12 y p = 1). Probar todo antes en el simulador con ruido. |
| Datos de Yahoo con huecos o emisoras que ya no cotizan | Documentar los huecos y usar la composición oficial de la BMV. Reportarlo como limitación. |
| Que lo cuántico sí gane en algo | ¡También es publicable! Hay que reportarlo con la misma rigurosidad. |
| Qiskit cambia de versión a mitad del proyecto | Fijar las versiones en `requirements.txt` desde el día 1. |

---

## 8. Siguientes pasos inmediatos
1. **Buscar asesor** en la UMSNH (Facultad de Ingeniería Eléctrica, Ciencias Físico-Matemáticas o Economía).
2. Crear una cuenta gratuita en IBM Quantum.
3. Leer **Shen 2026** y **Chuklanov 2026** completos. Del segundo, clonar su código.
4. Configurar el entorno de Python con versiones fijas.
5. Descargar los datos del IPC y explorar.

---

## Fuentes consultadas
- [Ahmad et al. 2026 – Quantum vs. Classical ML Benchmark](https://arxiv.org/html/2601.03802v1)
- [Shen 2026 – Quantum Kernels and the Cross-Section of Stock Returns](https://arxiv.org/pdf/2607.20168)
- [Chuklanov 2026 – Empirical De-Quantization ... Emerging Equity Market](https://arxiv.org/abs/2611.33942) · [código](https://github.com/alpha7en/QCML_Emerging_Market)
- [Stopfer y Wagner 2025 – Quantum Portfolio Optimization Benchmark](https://arxiv.org/pdf/2509.17876)
- [Trained, Frozen, or Absent (2026)](https://arxiv.org/pdf/2611.10801)
- [Re-evaluación de ventaja en tiempo de ejecución (2025)](https://arxiv.org/abs/2510.06337v1)
- [Benchmarking Quantum Solvers in Noisy Simulations (2025)](https://arxiv.org/html/2508.21123v1)
- [Quantifying advantages of quantum approximate algorithms for portfolio optimisation](https://arxiv.org/pdf/2410.16265)
- [Thanasilp et al. – Exponential concentration in quantum kernel methods](https://arxiv.org/html/2208.11060v2)
- [Bandwidth / concentración de kernels (2025)](https://arxiv.org/pdf/2503.05602v3)
- [Entangled tensor kernels (descuantización)](https://arxiv.org/pdf/2503.20683)
- [Quantum Finance: tutorial con la bolsa de Brasil](https://ar5iv.labs.arxiv.org/html/2208.04382)
- [HQNN-FSP](https://arxiv.org/pdf/2503.15403) · [QADQN](https://arxiv.org/pdf/2408.03088) · [Quantum reservoir computing](https://link.springer.com/article/10.1140/epjqt/s40507-026-00563-2)
- [Crítica a la afirmación de HSBC](https://www.goodreads.com/author_blog_posts/26107179-hsbc-unleashes-yet-another-qombie-a-zombie-claim-of-quantum-advantage)
- [Migración de QAOA a Qiskit 2.x](https://arxiv.org/abs/2512.08245v1) · [Notas de versión de qiskit-optimization](https://qiskit-community.github.io/qiskit-optimization/release_notes.html) · [qiskit-finance en PyPI](https://pypi.org/project/qiskit-finance)
- [IBM Quantum Open Plan](https://www.ibm.com/quantum/blog/open-plan-updates)
- [IEEE QCE 2026 – fechas](https://qce.quantum.ieee.org/2026/submission-deadlines/) · [MICAI](https://micai.org/calls/)
- [BMV – Información especial](https://bmv.com.mx/en/markets/special-information) · [Metodología S&P/BMV](https://www.spglobal.com/spdji/en/documents/methodologies/methodology-sp-bmv-indices-detail.pdf)
