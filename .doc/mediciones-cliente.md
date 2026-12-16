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
