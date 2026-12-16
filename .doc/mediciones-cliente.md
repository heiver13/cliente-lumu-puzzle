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
