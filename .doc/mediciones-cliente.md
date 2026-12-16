# Mediciones del cliente contra el servicio real

Medido el 16 dic 2026 con `main` en `0f33cd0` y la configuración de `.env.example`: k = 8, C = 32, ventana de 30 s y tope de 60 s para el cierre. Antes hubo una corrida que falló en el cierre por la carrera entre un 404 y un `ok:true` (corregida en el PR #10) y dejó 5 sesiones abiertas; no la cuento. Reinicié el servicio antes de la corrida 0. Las corridas 1 a 5 fueron seguidas, entre las 19:32 y las 19:38, con `.venv/bin/python -m puzzle_client`.

## Resultados

| Corrida | Resueltos | `UNI` / `NOR` / `LGN` | Peticiones/s | Cierre |
|---|---|---|---|---|
| 0 | 8 | 4 / 1 / 3 | 198 | 49,6 s |
| 1 | 6 | 6 / 0 / 0 | 193 | 40,4 s |
| 2 | 7 | 1 / 4 / 2 | 256 | 45,0 s |
| 3 | 6 | 1 / 4 / 1 | 237 | 27,7 s |
| 4 | 11 | 5 / 5 / 1 | 178 | 30,1 s |
| 5 | 6 | 6 / 0 / 0 | 147 | 57,4 s |
| **Media · rango** | **7,33 · 6–11** | | **202 · 147–256** | **41,7 s · 27,7–57,4** |

Las 6 terminaron con código de salida 0 y sin sesiones abiertas. En todas quedaron 8 mesas a medias al corte, una por mesa abierta, y el cierre las terminó todas. Las peticiones/s incluyen `/start`, `/get`, `/submit` y los reintentos, divididas por la ventana.

## Qué concluí

- **El tope del cierre era corto.** Lo había deducido de un solo `LGN` largo: 6.208 consultas (fase 1 §3) a 214 peticiones/s (§4), unos 29 s. Pero al corte quedan 8 mesas repartiéndose los 32 meseros, y el peor cierre llegó a 57,4 s, a 2,6 s del tope. Lo subí a **120 s**, el doble del peor medido. Un tope alto solo cuesta tiempo si algo falla; uno corto deja sesiones abiertas que solo libera un reinicio.
- **Resueltos: 7,33 de media**, con desviación estándar de unos 2,0 (error estándar de unos 0,8). La fase 1 dio 8,83 con k = 8 (§6.1). La diferencia es de unos 1,9 errores estándar: no es concluyente y el estado del servidor no era el mismo.
- **Peticiones/s: bajaron en cada corrida desde la 2** (256, 237, 178, 147). Coincide con el desgaste con el uso que la fase 1 dejó abierto (§7), y la corrida más lenta tuvo el cierre más largo. Con una sola serie no lo puedo afirmar.

## Límites

Son 6 corridas de una sola serie, con el servidor en un solo estado. No medí el cierre con el servidor desgastado durante horas, que es cuando la fase 1 vio caer el rendimiento a 100–138 peticiones/s (§6); ahí 120 s podría quedarse corto.

## Salida de las corridas

La corrida 0 se hizo aparte, justo antes de la serie.

```
== corrida 0
Resueltos en 30.0 s: 8 (LGN 3, NOR 1, UNI 4)
Peticiones/s: 198
Cierre: 8 a medias terminados en 49.6 s (no cuentan)
salida: 0
```

```
== corrida 1 19:32:13
Resueltos en 30.0 s: 6 (UNI 6)
Peticiones/s: 193
Cierre: 8 a medias terminados en 40.4 s (no cuentan)
salida: 0
== corrida 2 19:33:24
Resueltos en 30.0 s: 7 (LGN 2, NOR 4, UNI 1)
Peticiones/s: 256
Cierre: 8 a medias terminados en 45.0 s (no cuentan)
salida: 0
== corrida 3 19:34:39
Resueltos en 30.0 s: 6 (LGN 1, NOR 4, UNI 1)
Peticiones/s: 237
Cierre: 8 a medias terminados en 27.7 s (no cuentan)
salida: 0
== corrida 4 19:35:37
Resueltos en 30.1 s: 11 (LGN 1, NOR 5, UNI 5)
Peticiones/s: 178
Cierre: 8 a medias terminados en 30.1 s (no cuentan)
salida: 0
== corrida 5 19:36:38
Resueltos en 30.0 s: 6 (UNI 6)
Peticiones/s: 147
Cierre: 8 a medias terminados en 57.4 s (no cuentan)
salida: 0
```

## Serie 2: tiempo hasta ok:true con k = 8

Medido el 16 dic 2026 con `main` en `6ea55be`, la misma configuración y el tope del cierre ya en 120 s. Cinco corridas seguidas, entre las 20:00 y las 20:06, sin reiniciar el servicio desde la serie 1. El tiempo hasta `ok:true` va desde que se abre la mesa; solo cuentan las resueltas en la ventana.

| Corrida | Resueltos | Peticiones/s | Cierre | `UNI` mín · mediana | `NOR` mín · mediana | `LGN` mín · mediana |
|---|---|---|---|---|---|---|
| 1 | 11 | 247 | 18,7 s | 1,5 · 9,6 s | 8,8 · 11,4 s | 12,2 · 16,8 s |
| 2 | 4 | 249 | 40,4 s | 6,5 · 13,3 s | — | 16,6 · 16,6 s |
| 3 | 7 | 235 | 41,0 s | 2,4 · 10,1 s | 2,8 · 6,2 s | — |
| 4 | 7 | 238 | 53,0 s | 10,4 · 10,4 s | 7,3 · 14,6 s | 11,9 · 16,5 s |
| 5 | 9 | 172 | 17,6 s | 3,0 · 4,9 s | 11,0 · 16,2 s | — |

Las 5 terminaron con código de salida 0 y sin sesiones abiertas.

- **Resueltos: 7,6 de media (4–11).** Con la serie 1 son 11 corridas y 7,45 de media: el nivel se mantiene.
- **Cierre: el peor fue 53,0 s**, dentro del tope de 120 s. En 11 corridas el máximo sigue siendo 57,4 s.
- **Con 8 mesas abiertas, cada una tarda varias veces lo que tarda sola.** La mediana de `UNI` fue de 4,9 a 13,3 s, frente a 1,5 s de media con una sola mesa (fase 1 §5); `NOR` de 6,2 a 16,2 s frente a 2,7 s; `LGN` unos 16,5 s frente a 8,0 s. Las medianas salen optimistas: las mesas lentas no alcanzan a cerrar antes del corte y no aparecen.

Esto es lo que me hizo pensar en concentrar a los meseros al final: repartiendo por turnos, una mesa necesita del orden de 10 s para cerrar, y con los 32 meseros en una sola, un `UNI` completo tarda unos 1,5 s.

```
== corrida 1 20:00:34
Resueltos en 30.1 s: 11 (LGN 2, NOR 2, UNI 7)
Peticiones/s: 247
Cierre: 8 a medias terminados en 18.7 s (no cuentan)
Hasta ok:true: LGN mín 12.2 s, mediana 16.8 s · NOR mín 8.8 s, mediana 11.4 s · UNI mín 1.5 s, mediana 9.6 s
salida: 0
== corrida 2 20:01:23
Resueltos en 30.0 s: 4 (LGN 1, UNI 3)
Peticiones/s: 249
Cierre: 8 a medias terminados en 40.4 s (no cuentan)
Hasta ok:true: LGN mín 16.6 s, mediana 16.6 s · UNI mín 6.5 s, mediana 13.3 s
salida: 0
== corrida 3 20:02:34
Resueltos en 30.0 s: 7 (NOR 2, UNI 5)
Peticiones/s: 235
Cierre: 8 a medias terminados en 41.0 s (no cuentan)
Hasta ok:true: NOR mín 2.8 s, mediana 6.2 s · UNI mín 2.4 s, mediana 10.1 s
salida: 0
== corrida 4 20:03:45
Resueltos en 30.0 s: 7 (LGN 2, NOR 4, UNI 1)
Peticiones/s: 238
Cierre: 8 a medias terminados en 53.0 s (no cuentan)
Hasta ok:true: LGN mín 11.9 s, mediana 16.5 s · NOR mín 7.3 s, mediana 14.6 s · UNI mín 10.4 s, mediana 10.4 s
salida: 0
== corrida 5 20:05:09
Resueltos en 30.0 s: 9 (NOR 4, UNI 5)
Peticiones/s: 172
Cierre: 8 a medias terminados en 17.6 s (no cuentan)
Hasta ok:true: NOR mín 11.0 s, mediana 16.2 s · UNI mín 3.0 s, mediana 4.9 s
salida: 0
```

## Serie 3: final concentrado, con y sin

Medido el 16 dic 2026 con `main` en `e9b63ef`, entre las 21:04 y las 21:17, sin reiniciar el servicio desde la serie 2. Seis rondas; en cada una corrí `--endgame 0` (sin final) y `--endgame 4` (con final), alternando cuál iba primero (0 → 4 en las rondas impares, 4 → 0 en las pares), como en la fase 1 §6. El resto, igual: k = 8, C = 32, 30 s. «Últimos 4 s» son los `ok:true` que llegaron en los últimos 4 s de la ventana (`PUZZLE_TAIL`).

| Ronda | Orden | Resueltos sin · con | Últimos 4 s sin · con | Cierre sin · con (mesas a medias) |
|---|---|---|---|---|
| 1 | 0 → 4 | 9 · 10 | 0 · 1 | 28,3 s (8) · 24,4 s (7) |
| 2 | 4 → 0 | 5 · 8 | 0 · 2 | 38,6 s (8) · 28,0 s (6) |
| 3 | 0 → 4 | 10 · 12 | 1 · 3 | 35,3 s (8) · 32,9 s (5) |
| 4 | 4 → 0 | 8 · 14 | 1 · 5 | 26,3 s (8) · 7,7 s (3) |
| 5 | 0 → 4 | 6 · 10 | 2 · 3 | 58,6 s (8) · 22,2 s (5) |
| 6 | 4 → 0 | 8 · 12 | 1 · 3 | 13,9 s (8) · 35,9 s (5) |
| **Media** | | **7,67 · 11,0** | **0,83 · 2,83** | **33,5 s · 25,2 s** |

Las 12 terminaron con código de salida 0 y sin sesiones abiertas. Peticiones/s: 247 de media sin final y 240 con final.

- **Últimos 4 s: +2,0 `ok:true` por ronda con el final** (error estándar de unos 0,45, unas 4,5 veces), y ganó en las 6 rondas: 17 frente a 5. Es la medida con menos ruido, porque solo mira el tramo donde las dos variantes hacen algo distinto.
- **Total: +3,33 por ronda** (error estándar de unos 0,7), también en las 6. Pero en los primeros 26 s las dos variantes hacen lo mismo, y aun así la que tenía el final resolvió +1,33 de media en ese tramo: eso es ruido del sorteo de mesas. El efecto real está más cerca de +2 que de +3,3.
- **Cierre más corto:** quedan de 3 a 7 mesas a medias en vez de siempre 8, y la media baja de 33,5 s a 25,2 s. El peor fue 58,6 s, sin final, dentro del tope de 120 s.

Con esto encendí el final por defecto: `PUZZLE_ENDGAME=4`.

**Límites.** Seis rondas de una sola serie, con el servidor en un solo estado. Solo probé 4 s: no sé si 2 o 6 s rinden más. La estimación del costo (Good-Turing, o 1 / (pedidos + 1) sin piezas sueltas) no la validé por separado; lo que está medido es el efecto del conjunto.

```
== ronda 1 endgame 0 21:04:42
Resueltos en 30.0 s: 9 (NOR 4, UNI 5) · en los últimos 4 s: 0
Peticiones/s: 233
Cierre: 8 a medias terminados en 28.3 s (no cuentan)
Hasta ok:true: NOR mín 3.7 s, mediana 9.0 s · UNI mín 3.5 s, mediana 9.6 s
salida: 0
== ronda 1 endgame 4 21:05:41
Resueltos en 30.0 s: 10 (LGN 3, NOR 3, UNI 4) · en los últimos 4 s: 1
Peticiones/s: 249
Cierre: 7 a medias terminados en 24.4 s (no cuentan)
Hasta ok:true: LGN mín 5.6 s, mediana 15.6 s · NOR mín 5.5 s, mediana 11.6 s · UNI mín 5.4 s, mediana 6.5 s
salida: 0
== ronda 2 endgame 4 21:06:36
Resueltos en 30.0 s: 8 (LGN 1, NOR 3, UNI 4) · en los últimos 4 s: 2
Peticiones/s: 254
Cierre: 6 a medias terminados en 28.0 s (no cuentan)
Hasta ok:true: LGN mín 11.7 s, mediana 11.7 s · NOR mín 4.7 s, mediana 16.9 s · UNI mín 4.6 s, mediana 10.5 s
salida: 0
== ronda 2 endgame 0 21:07:35
Resueltos en 30.0 s: 5 (LGN 3, NOR 1, UNI 1) · en los últimos 4 s: 0
Peticiones/s: 243
Cierre: 8 a medias terminados en 38.6 s (no cuentan)
Hasta ok:true: LGN mín 13.7 s, mediana 19.8 s · NOR mín 20.5 s, mediana 20.5 s · UNI mín 8.3 s, mediana 8.3 s
salida: 0
== ronda 3 endgame 0 21:08:44
Resueltos en 30.0 s: 10 (LGN 1, NOR 3, UNI 6) · en los últimos 4 s: 1
Peticiones/s: 247
Cierre: 8 a medias terminados en 35.3 s (no cuentan)
Hasta ok:true: LGN mín 9.5 s, mediana 9.5 s · NOR mín 3.8 s, mediana 13.0 s · UNI mín 2.4 s, mediana 5.1 s
salida: 0
== ronda 3 endgame 4 21:09:49
Resueltos en 30.0 s: 12 (LGN 1, NOR 3, UNI 8) · en los últimos 4 s: 3
Peticiones/s: 234
Cierre: 5 a medias terminados en 32.9 s (no cuentan)
Hasta ok:true: LGN mín 21.6 s, mediana 21.6 s · NOR mín 8.3 s, mediana 9.5 s · UNI mín 1.8 s, mediana 7.1 s
salida: 0
== ronda 4 endgame 4 21:10:53
Resueltos en 30.0 s: 14 (LGN 2, NOR 3, UNI 9) · en los últimos 4 s: 5
Peticiones/s: 235
Cierre: 3 a medias terminados en 7.7 s (no cuentan)
Hasta ok:true: LGN mín 5.4 s, mediana 8.8 s · NOR mín 10.1 s, mediana 11.4 s · UNI mín 3.2 s, mediana 4.4 s
salida: 0
== ronda 4 endgame 0 21:11:31
Resueltos en 30.0 s: 8 (LGN 2, NOR 2, UNI 4) · en los últimos 4 s: 1
Peticiones/s: 262
Cierre: 8 a medias terminados en 26.3 s (no cuentan)
Hasta ok:true: LGN mín 12.4 s, mediana 13.3 s · NOR mín 8.1 s, mediana 8.3 s · UNI mín 2.7 s, mediana 4.4 s
salida: 0
== ronda 5 endgame 0 21:12:27
Resueltos en 30.0 s: 6 (LGN 1, NOR 2, UNI 3) · en los últimos 4 s: 2
Peticiones/s: 250
Cierre: 8 a medias terminados en 58.6 s (no cuentan)
Hasta ok:true: LGN mín 27.3 s, mediana 27.3 s · NOR mín 8.0 s, mediana 13.9 s · UNI mín 3.2 s, mediana 6.1 s
salida: 0
== ronda 5 endgame 4 21:13:56
Resueltos en 30.0 s: 10 (LGN 1, NOR 3, UNI 6) · en los últimos 4 s: 3
Peticiones/s: 238
Cierre: 5 a medias terminados en 22.2 s (no cuentan)
Hasta ok:true: LGN mín 19.8 s, mediana 19.8 s · NOR mín 9.8 s, mediana 10.2 s · UNI mín 1.5 s, mediana 7.9 s
salida: 0
== ronda 6 endgame 4 21:14:49
Resueltos en 30.0 s: 12 (LGN 1, NOR 5, UNI 6) · en los últimos 4 s: 3
Peticiones/s: 232
Cierre: 5 a medias terminados en 35.9 s (no cuentan)
Hasta ok:true: LGN mín 27.4 s, mediana 27.4 s · NOR mín 4.9 s, mediana 11.0 s · UNI mín 2.9 s, mediana 8.9 s
salida: 0
== ronda 6 endgame 0 21:15:55
Resueltos en 30.0 s: 8 (NOR 2, UNI 6) · en los últimos 4 s: 1
Peticiones/s: 248
Cierre: 8 a medias terminados en 13.9 s (no cuentan)
Hasta ok:true: NOR mín 5.3 s, mediana 9.4 s · UNI mín 6.8 s, mediana 11.9 s
salida: 0
FIN
```
