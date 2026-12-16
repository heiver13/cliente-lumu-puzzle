# Fase 1 · Investigación del servicio puzzle

Servicio local `http://127.0.0.1:8081`, investigado solo a través de su API HTTP. Todas las cifras están medidas el 14 dic 2026, salvo que se indique lo contrario.

## Conclusión

Para resolver la mayor cantidad de rompecabezas en un límite de 30 segundos:

1. Mantener **k rompecabezas abiertos a la vez** (k configurable, **8 por defecto**), cada uno en su sesión (`GET /start`), que compartan **un único tope de C peticiones en curso** (C configurable, **32 por defecto**).
2. En cada uno, consultar `GET /get/n` con n = 0, 1, 2… y guardar las piezas en un diccionario por `id`.
3. Cada vez que llega un `id` nuevo y los `id` van de 0 a max sin huecos, enviar `POST /submit` con **todas las palabras, repetidas incluidas, ordenadas por `id`**.
4. Al recibir `ok:true`, la sesión se cierra: abrir el siguiente rompecabezas en su lugar. Si llega `ok:false`, seguir consultando en la misma sesión.
5. Al llegar al corte de 30 s, cancelar las consultas en vuelo y contar solo los `ok:true` anteriores al corte. Las sesiones que quedan a medias hay que resolverlas después hasta `ok:true`, porque si se abandonan cuentan para el tope de 100.

No hace falta una regla de «X consultas sin `id` nuevo»: `/submit` es barato y no penaliza, así que él mismo dice cuándo parar (secciones 2 y 3).

**Lo que sostiene el 8:** en la corrida A (6 rondas de 30 s con k = 3, 4, 6 y 8 alternados), k = 8 resolvió **8,83 rompecabezas por ventana frente a 4,50 con k = 3**, y ganó en las 6 rondas (+4,3 de media, error estándar 1,2). En la corrida B, con 16 y 24 a la vez, el número de resueltos baja (sección 6.1). Antes, en la v2, k = 3 ya había superado a resolver uno tras otro (7,75 frente a 4,62). La ganancia no viene de consultar más rápido: con varios en curso, los rompecabezas baratos se terminan mientras uno caro sigue consultando, y el corte se lleva sobre todo los caros.

**Por qué k y C son configurables:**

- **El ruido entre corridas es grande.** k = 3 dio 7,75 en una corrida y 4,50 en otra, y en la corrida A k = 4 (7,17) superó a k = 6 (6,17). El 8 es el mejor valor medido, no un óptimo exacto.
- **El desgaste del servidor es el mayor riesgo.** Tras horas de uso, el servidor bajó de unas 214 a unas 100–138 peticiones/s, y en esas condiciones el paralelo no mostró ganancia (v1, sección 6). Quien lo evalúe puede correrlo con el servidor recién iniciado o con horas de uso. Ni el 8 ni el 32 están medidos en un servidor desgastado.

## 1. Hipótesis inicial: `n` es un número de consulta, no una posición

**Confirmada.**

| Pregunta | Resultado medido |
|---|---|
| ¿`n=0` es la primera pieza? | No. En distintas sesiones devolvió `id` 55, 32, 18, 87… |
| ¿Es determinista? | Sí. El mismo `n` da la misma pieza dentro de una sesión. Entre sesiones cambia. |
| ¿Dos `n` distintos dan piezas distintas? | No. Un mismo `id` llegó a salir 517 veces en 3.000 consultas. |
| ¿Hay límite de `n`? | No se encontró. `n=100000` funciona. |
| ¿Los `id` tienen huecos? | No. Siempre van de 0 a K−1, con K entre 23 y 97 según la sesión. |
| Errores | `n` negativo o no numérico → 400. Sesión desconocida → 404. |

### Campo no documentado: `distribution`

`/start` devuelve `{"distribution": "...", "session_id": "..."}`. El valor indica con qué frecuencia sale cada pieza:

| Tipo | Veces que sale cada `id` en 3.000 consultas | Consulta en que aparece el último `id` nuevo |
|---|---|---|
| `UNI` (uniforme) | 17–71, parejo | 195–360 |
| `NOR` (normal) | 3–86 | 437–1.008 |
| `LGN` (log-normal) | 3–517, muy sesgado | 398–6.199 (20 sesiones) |

Sobre 173 sesiones, cada tipo salió en torno a un tercio de las veces: `UNI` 35%, `NOR` 31% y `LGN` 34%.

### Palabras repetidas

Una misma palabra aparece con `id` distintos (por ejemplo, `tiger` en 5, 8, 14 y 53). Un mismo `id` siempre tiene la misma palabra. **El `id` identifica la pieza; la palabra no.**

## 2. Qué acepta `/submit`

Cada variante se probó en una sesión nueva con la colección completa (`id` de 0 a max, sin huecos ni errores).

| Variante enviada | Respuesta |
|---|---|
| Ordenadas por `id`, de menor a mayor | **`ok:true`** |
| Ordenadas por `id`, de mayor a menor | `ok:false` |
| En el orden en que aparecieron al consultar | `ok:false` |
| Sin palabras repetidas | `ok:false` (los repetidos cuentan) |
| Falta la última pieza | `ok:false` |
| Con una pieza de más | `ok:false` |
| Orden alfabético | `ok:false` |
| Solo las dos primeras intercambiadas | `ok:false` (el orden es estricto) |

La variante válida se confirmó en sesiones `UNI` y `NOR`, y en las 20 sesiones `LGN` de la sección 3.

### Ciclo de vida de la sesión

- `ok:false` **no cierra** la sesión: `/get` sigue funcionando.
- Tras `ok:true`, la sesión desaparece: `/get` y `/submit` responden `404 unknown session`.

### Entradas malformadas

| Caso | Respuesta |
|---|---|
| `words: []` o sin el campo `words` | **200 `ok:false`** |
| `words` que no es lista, lista de números o JSON roto | 400 `invalid JSON body` |
| Sin `session_id` o con una sesión desconocida | 404 `unknown session` |

Un error nuestro (lista vacía o sin `words`) se ve igual que una solución mal ordenada. Hay que validar la lista antes de enviarla.

## 3. Criterio de parada en `LGN`

En `LGN` se pierden piezas raras o se gasta tiempo de más. Se recolectaron **20 sesiones `LGN`** con 15.000 consultas cada una (unas 300.000 en total, sin errores). Todas se confirmaron con `ok:true`, así que el número real de piezas de cada sesión es seguro.

- Piezas por sesión: entre 24 y 97.
- La pieza más rara sale entre 3 y 35 veces cada 10.000 consultas.
- Racha más larga sin `id` nuevo antes de completar: **3.939 consultas**.

### Regla «parar tras X consultas seguidas sin `id` nuevo»

La regla falla si, antes de encontrar la última pieza, hubo una racha sin novedades de X o más. Para medir fallos del 1% o del 0,1%, que 20 sesiones no pueden mostrar, se generaron 5.000 réplicas por sesión con la frecuencia medida de cada pieza.

| X | Fallos en las 20 reales | Fallo en réplicas | Consultas en promedio | Consultas p95 |
|---|---|---|---|---|
| 1.000 | 7/20 | 25,3% | 2.576 | 4.087 |
| 2.000 | 2/20 | 8,0% | 3.878 | 5.932 |
| 3.000 | 2/20 | 3,3% | 5.000 | 7.419 |
| 4.000 | 0/20 | 1,5% | 6.061 | 8.716 |
| 5.000 | 0/20 | 0,8% | 7.093 | 9.870 |
| 6.000 | 0/20 | 0,5% | 8.113 | 10.959 |
| 8.000 | 0/20 | 0,18% | 10.133 | 13.029 |
| 10.000 | 0/20 | 0,085% | 12.141 | 15.059 |

**Las réplicas se quedan cortas.** El percentil medio de la racha real dentro de sus réplicas fue 0,62; si fueran fieles daría 0,50. Con X = 3.000 fallaron de verdad 2 de 20 (10%), frente al 3,3% de las réplicas. Con 20 sesiones la diferencia no es concluyente (unas 1,8 desviaciones estándar), pero sus porcentajes deben leerse como un mínimo.

### Comparación con usar `/submit` para saber cuándo parar

Sobre las mismas 20 sesiones reales:

| Estrategia | Fallos | Consultas en promedio | Máximo |
|---|---|---|---|
| Mínimo posible (sabiendo de antemano cuántas piezas hay) | 0 | 2.281 | 6.200 |
| X fija = 3.000 | 2 | 4.924 | 6.816 |
| X fija = 5.000 | 0 | 7.281 | 11.200 |
| X fija = 10.000 | 0 | 12.281 | 16.200 |
| **Enviar al no haber huecos, de 32 en 32** | **0** | **2.299** | 6.208 |
| Enviar al no haber huecos, de 1.000 en 1.000 | 0 | 2.750 | 7.000 |

Enviar en cuanto no hay huecos queda a menos del 1% del mínimo posible y hace de media un envío por rompecabezas.

## 4. Costos y límites del servicio

| Medición | Resultado |
|---|---|
| Latencia de `/get` (secuencial) | ~112 ms de media, p95 204 ms |
| Latencia de `/submit` (secuencial) | ~4 ms de media, p95 6 ms |
| 300 `ok:false` seguidos | Sin bloqueo ni lentitud; el envío correcto del final dio `ok:true` |
| Tope de sesiones abiertas | **100**; la siguiente recibe `503 too many open sessions` |
| Reinicio del servicio | Borra las sesiones y libera el tope |
| Caducidad de sesiones | **No medida** (se detuvo: si cada sesión se resuelve hasta `ok:true`, ninguna queda abierta) |

Las sesiones abandonadas siguen abiertas. El tope se alcanzó porque los scripts anteriores dejaban sesiones sin cerrar (`tiempo_sesiones.py` incluso abría sesiones a propósito hasta recibir el 503). Ningún script las cerró: las liberó el reinicio del servicio. Desde entonces, cada script resuelve sus sesiones hasta `ok:true`.

### Concurrencia

Peticiones `/get` por segundo según cuántas hay en curso (C). Tres rondas alternando el orden, sin errores. Medido con `tiempo_concurrencia.py` tras el reinicio, con **una sola sesión abierta a la vez**, que se cerraba con `ok:true` antes de abrir la siguiente (líneas 17–35).

| C | Peticiones/s |
|---|---|
| 16 | 108 |
| 24 | 184 |
| **32** | **214** |
| 40 | 110 |
| 48 | 90 |

Con 64 y 128, en otra medición, dio entre 85 y 99. **Más de 32 en curso hunde el rendimiento**: probablemente el servidor atiende unas 32 peticiones a la vez.

**El 32 y el 100 son límites independientes.** El 100 lo impone el servidor: es el máximo de sesiones abiertas y al pasarlo responde 503. El 32 no lo impone el servidor: es el número de peticiones en curso con el que responde más rápido. Pasar de 32 no da error, solo lentitud. Con 8 rompecabezas a la vez, el que limita es el 32, repartido entre los 8.

## 5. Rompecabezas por minuto, uno tras otro

Ritmo continuo, sin corte de tiempo: un rompecabezas a la vez con C = 32, en una ventana de 2 minutos en la que cada rompecabezas empezado se terminó.

| Tipo | Rompecabezas | Tiempo medio |
|---|---|---|
| `UNI` | 9 | 1,5 s |
| `NOR` | 14 | 2,7 s |
| `LGN` | 10 | 8,0 s |

Con la mezcla medida: 0,35 × 1,5 + 0,31 × 2,7 + 0,34 × 8,0 ≈ **4,1 s por rompecabezas**, unos 14,7 por minuto. La mejor ventana medida dio 15,1 por minuto. `LGN` se lleva unos dos tercios del tiempo.

Las ventanas cortas son ruidosas por el sorteo de tipos. Con un corte de tiempo real, este ritmo continuo no es la cifra que cuenta: los rompecabezas que quedan a medias al cortar son trabajo perdido. La sección 6 mide ese caso.

## 6. ¿Uno tras otro o varios a la vez?

Cada rompecabezas es una sesión y `ok:true` la cierra, así que en 30 segundos el cliente abre muchas sesiones de todos modos. La pregunta es si resolverlas una tras otra o varias a la vez. Nada lo prohíbe.

**Hipótesis previa:** el límite es el servidor (unas 214 peticiones/s con 32 en curso) y cada rompecabezas necesita las mismas consultas, así que el paralelo solo recuperaría el desperdicio entre rompecabezas: las peticiones en vuelo cuando llega el `ok:true` y el tiempo de abrir la siguiente sesión. Ganancia estimada: 3–5%.

**Prueba** (`tiempo_paralelo.py`): k = 1, 2 o 3 rompecabezas a la vez compartiendo un único tope de 32 peticiones en curso. Ventanas de 30 segundos, 8 rondas por k, con el orden de k alternado en cada ronda. Solo cuentan los `ok:true` antes del corte. Lo que queda a medias se termina después, sin contarlo, para no dejar sesiones abiertas.

### Resultado (v2, servidor recién reiniciado)

| | k = 1 (uno tras otro) | k = 2 | k = 3 |
|---|---|---|---|
| Rompecabezas por ventana (media) | 4,62 | 5,25 | **7,75** |
| Desviación estándar · rango | 2,07 · 2–7 | 2,12 · 2–9 | 2,12 · 4–10 |
| Peticiones/s | 158 | 164 | 167 |
| Consultas tiradas tras el `ok:true`, por rompecabezas | 31 | 17 | 10 |
| Consultas perdidas en rompecabezas a medias al cortar | 16% | 25% | 37% |
| Resueltos `UNI` / `NOR` / `LGN` (total de 8 ventanas) | 12 / 12 / 13 | 17 / 12 / 13 | 31 / 22 / 9 |
| Trabajo resuelto, ponderado por costo* | 154 | 162 | 178 |

\* Suma de rompecabezas resueltos ponderados por su tiempo medio en la sección 5 (1,5 s `UNI`, 2,7 s `NOR`, 8,0 s `LGN`).

Comparando ronda a ronda, k = 3 resolvió más que k = 1 en 7 de 8 rondas, con +3,1 rompecabezas de media (+68%). Unas 3 desviaciones estándar: no es ruido.

### Por qué gana mucho más del 3–5%

- **La hipótesis acierta en lo mecánico.** Las consultas tiradas tras el `ok:true` bajan de 31 a 10 por rompecabezas y las peticiones/s suben un 6%.
- **Faltaba el efecto del corte.** Con 3 en curso, los `UNI` y `NOR` se terminan mientras un `LGN` sigue consultando; uno tras otro, un `LGN` bloquea a todos los que vienen detrás. Al cortar se pierde más trabajo (37% frente a 16%), pero lo perdido son sobre todo rompecabezas caros, y lo que cuenta es el número de rompecabezas. Se ve en la mezcla resuelta: 31 `UNI` y 9 `LGN` con k = 3, frente a 12 y 13 uno tras otro.

### La primera corrida (v1) no mostraba ganancia

| | k = 1 | k = 2 | k = 3 |
|---|---|---|---|
| Rompecabezas por ventana (media) | 4,5 | 5,0 | 5,0 |
| Peticiones/s | 138 | 130 | 123 |

Diferencias entre ambas corridas:

- **Un fallo del script en la v1:** las consultas de un rompecabezas que esperaban turno en el tope compartido salían igual tras su `ok:true`. Explica poco: unas 31 consultas por rompecabezas, alrededor del 4%.
- **El estado del servidor:** la v1 corrió con el servidor en marcha desde hacía horas (123–138 peticiones/s); la v2, recién reiniciado (158–167).

La v2 es la medición válida, porque usa el script corregido y el servidor recién iniciado. Aun así, una sola corrida de 8 rondas no descarta que el resultado dependa del estado del servidor.

### 6.1 ¿Cuántos a la vez? (k = 3 a 24)

Dos corridas más, con el mismo tope global de 32 y ventanas de 30 s. Solo se comparan los valores de k medidos dentro de la misma corrida, porque el nivel cambia mucho de una corrida a otra (k = 3: 7,75 en la v2, 4,50 aquí).

| k | 3 | 4 | 6 | **8** | 16 | 24 |
|---|---|---|---|---|---|---|
| Corrida A (6 rondas) | 4,50 | 7,17 | 6,17 | **8,83** | — | — |
| Corrida B (2 rondas) | — | — | — | **10,5** (9, 12) | 6,5 (6, 7) | 4,5 (5, 4) |
| Perdido al corte, A | 41% | 45% | 57% | 54% | — | — |

- **Hasta k = 8 sube:** k = 8 superó a k = 3 en las 6 rondas de la corrida A, por +4,3 de media (error estándar 1,2).
- **Con 16 y 24 baja:** al repartir 32 peticiones en curso entre tantos rompecabezas, ni los `UNI` llegan a terminar en 30 s. Con k = 24 se terminaron 4–5 y se perdieron unas 4.400–5.300 consultas al cortar, frente a ~2.100 con k = 8.
- **Óptimo: alrededor de k = 8.** Por la falta de puntos entre 8 y 16 no se sabe si un valor intermedio (10–12) rinde algo más. La corrida B se cortó tras 2 rondas por tiempo: es poca muestra, pero coincide en las dos rondas.

## 7. Preguntas abiertas

- **¿La ventaja del paralelo se mantiene con el servidor degradado?** Es el mayor riesgo. La v1 no la mostró, y ni k = 8 ni C = 32 se midieron con el servidor desgastado. Repetir la comparación tras horas de uso lo resolvería.
- **k entre 8 y 16.** No se midió; 10–12 podría rendir algo más que 8. La corrida de k = 16 y 24 solo tiene 2 rondas.
- **Caducidad de sesiones.** No medida.
- **Descartar `LGN` al abrirlos.** Cada descarte deja una sesión abierta y choca con el tope de 100. El paralelo consigue un efecto parecido sin abandonar sesiones.
- **Patrón entre `n` e `id`.** Descartado por no aportar a esta fase.
- **Caída del rendimiento con el uso** (de unas 214–240 a unas 100–138 peticiones/s). Un reinicio la corrige; no se aisló la causa.

## 8. Comprobaciones para la fase 2

- [ ] Si `/start` responde 503, no abrir más sesiones: resolver las abiertas o reiniciar el servicio.
- [ ] Resolver k rompecabezas a la vez con un único tope compartido de C peticiones en curso. Ambos configurables, con 8 y 32 por defecto.
- [ ] Al llegar a los 30 s, cancelar las consultas en vuelo, contar solo los `ok:true` anteriores al corte y no dejar abandonadas las sesiones a medias: terminarlas hasta `ok:true` fuera del conteo, o la siguiente ejecución puede chocar con el tope de 100.
- [ ] Antes de enviar cada consulta, comprobar si su rompecabezas ya se resolvió mientras esperaba turno en el tope.
- [ ] Volver a medir las peticiones/s si cambia el entorno o el servidor lleva horas en marcha, y ajustar C (y k) según el resultado.
- [ ] Antes de cada `/submit`, comprobar que la lista no esté vacía y que los `id` vayan de 0 a max.
- [ ] Enviar todas las palabras ordenadas por `id`, sin quitar repetidas.
- [ ] Ante `ok:false`, seguir consultando en la misma sesión, sin abandonarla.
- [ ] Poner un límite alto de `n` (por ejemplo, 60.000) como salvaguarda, no como regla de parada.

## Anexo · Scripts y datos

Entorno: Python 3.14 con un entorno virtual en `.venv/` (raíz del proyecto) y `httpx` 0.29. Los scripts se ejecutan desde la raíz, por ejemplo `.venv/bin/python Fase1-investigacion/explore.py 500 32`.

| Script | Qué mide | Salida |
|---|---|---|
| `explore.py` | Una sesión: piezas, huecos desde 0, repeticiones, curva de descubrimiento | stdout (JSON) |
| `multi_sesion.py` | Resumen de `explore.py` en varias sesiones | stdout |
| `submit_probe.py` | Variantes de `/submit`, ciclo de vida, entradas malformadas | `resultados_submit.json` |
| `lgn_recolectar.py` | Secuencias crudas de sesiones `LGN`, confirmadas con `/submit` | `datos/lgn_sesiones.jsonl` |
| `lgn_analizar.py` | Regla X: fallos reales y réplicas | `datos/lgn_sesiones_resumen.json` |
| `tiempo_costos.py` | Latencias, penalización de `ok:false`, sesiones abiertas | `datos/tiempo_costos.json`* |
| `tiempo_estrategias.py` | Regla X frente a enviar al no haber huecos, sobre datos `LGN` | stdout |
| `tiempo_sesiones.py` | Tope de sesiones y caducidad (detenido antes de medir la caducidad) | `datos/tiempo_sesiones.json`* |
| `tiempo_por_puzzle.py` | Rompecabezas por minuto según la concurrencia | `datos/tiempo_por_puzzle_orden_{asc,desc}.jsonl` |
| `tiempo_concurrencia.py` | Peticiones/s según la concurrencia, en rondas alternas | `datos/tiempo_concurrencia.json` |
| `tiempo_paralelo.py` | Uno tras otro frente a k a la vez, en ventanas de 30 s | `datos/tiempo_paralelo.jsonl` y `.log` (v2), `datos/tiempo_paralelo_v1.*` (v1), `datos/tiempo_paralelo_k_alto.*` (k = 3–8), `datos/tiempo_paralelo_k_max.*` (k = 8–24, cortada) |

\* No llegaron a escribir su archivo: `tiempo_costos.py` se detuvo con el 503 del tope y `tiempo_sesiones.py` se canceló. Sus resultados de este documento salen de la salida por consola.

Otros archivos:

- `datos_lgn_recolectar.log`: registro de la recolección `LGN`.
- `datos/expiracion_sesiones.log`: consulta periódica de `/start` mientras el tope estaba lleno.
- `explainer/fase1-investigacion.html`: página de estudio de esta fase, rehecha con las conclusiones finales (8 a la vez). Publicada como artefacto privado.

Los scripts que consultan piezas usan la función `fetch` de `explore.py`: consultan en paralelo con un semáforo, reintentan hasta 3 veces los errores 5xx, de red y las respuestas malformadas, y devuelven el error en lugar de abortar la corrida. Las piezas se guardan en un diccionario por `id`. La excepción es `tiempo_sesiones.py`, que abre y consulta sesiones de una en una.
