# Cliente para el servicio puzzle

Este cliente resuelve todos los rompecabezas que puede en 30 segundos contra el servicio `puzzle`. En las últimas mediciones resolvió **11 de media por ventana** (de 8 a 14).

No lo escribí de una vez. Primero estudié el servicio sin escribir el cliente, midiendo cada duda. Después lo construí en PRs pequeños, y cada vez que lo corrí contra el servicio real aprendí algo que las pruebas no mostraban. Este README cuenta ese recorrido. Los datos completos están en [`.doc/resultados-fase1.md`](.doc/resultados-fase1.md) (la investigación) y [`.doc/mediciones-cliente.md`](.doc/mediciones-cliente.md) (las corridas del cliente).

## Cómo ejecutarlo

Necesitas Python 3.14 y el servicio `puzzle` corriendo en `http://127.0.0.1:8081`.

```bash
python3.14 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cp .env.example .env
.venv/bin/python -m puzzle_client
```

Al terminar imprime un resumen como este:

```
Resueltos en 30.0 s: 14 (LGN 2, NOR 3, UNI 9) · en los últimos 4 s: 5
Peticiones/s: 235
Cierre: 3 a medias terminados en 7.7 s (no cuentan)
Hasta ok:true: LGN mín 5.4 s, mediana 8.8 s · NOR mín 10.1 s, mediana 11.4 s · UNI mín 3.2 s, mediana 4.4 s
```

Solo cuentan los rompecabezas resueltos dentro de los 30 s. Los que quedan a medias al cortar se terminan después, sin contarlos, para no dejar sesiones abiertas en el servicio.

La configuración está en `.env`, y cada valor lleva un comentario con la medición de la que sale o con el aviso de que no está medido. Puedes cambiar algunos valores desde la línea de comandos:

```bash
.venv/bin/python -m puzzle_client --k 8 --c 32 --duration 30 --endgame 4 --url http://127.0.0.1:8081
```

Para correr las pruebas, que no necesitan el servicio:

```bash
.venv/bin/python -m pytest
.venv/bin/ruff check .
```

**Si el servicio no tiene cupo.** El servicio admite 100 sesiones abiertas a la vez. Si `/start` responde 503, el cliente no abre más sesiones en esa corrida y sigue con las que ya tiene abiertas. En la investigación el 503 solo apareció al llegar a ese tope, y las sesiones solo se liberaron con `ok:true` o reiniciando el servicio. No medí si caducan solas. Si te pasa, reinicia el servicio antes de correr el cliente. Lo mismo vale si el resumen dice que quedaron sesiones abiertas: el código de salida es 1 en ese caso y si hubo un error.

## Estrategia

### Corrección

- **Una pieza se identifica por su `id`, no por su palabra.** La misma palabra puede venir con varios `id`.
- **Envío todas las palabras ordenadas por `id`, con las repetidas.** Probé ocho variantes y solo esta da `ok:true`.
- **Envío en cuanto los `id` van de 0 al máximo sin huecos.** Si la respuesta es `ok:false`, sigo pidiendo piezas en la misma sesión, porque un `ok:false` no la cierra.
- **Nunca envío una lista vacía.** El servicio la responde con `ok:false`, igual que una solución mal ordenada, y no tendría forma de distinguir un error mío.
- **Trato un 404 como una mesa cerrada, no como un error.** Pasa cuando otro pedido de la misma mesa recibió `ok:true` un instante antes.
- **No dejo sesiones abandonadas.** Cuentan para el tope de 100 y bloquearían la siguiente corrida.

### Velocidad

La imagen que me sirvió es un restaurante. Cada rompecabezas es una **mesa** y cada petición en curso es un **mesero**. Hay un **jefe** que decide a qué mesa va cada mesero.

- **8 mesas abiertas a la vez.** Resolver de una en una es lento porque una mesa difícil frena a todas las que vienen detrás. Con 8 a la vez, las fáciles terminan mientras la difícil sigue.
- **32 meseros.** Con 32 peticiones en curso el servicio respondió más rápido. Con más, se hundió.
- **Cada mesero pregunta al jefe justo cuando queda libre**, y el jefe reparte por turnos. Así ningún mesero va a una mesa que ya se resolvió.
- **En los últimos 4 segundos, todos los meseros van a la mesa más barata de cerrar.** Repartir por turnos al final deja 8 mesas a medias que no cuentan. Concentrarse en la que tiene más cerca el `ok:true` hace que alguna alcance a cerrar.

## El recorrido y sus desafíos

### 1. ¿Qué es `n`?

Mi primera hipótesis fue que `/get/n` daba la pieza en la posición `n`. No: `n = 0` devolvió `id` 55 en una sesión y 32 en otra. `n` es un número de consulta, y las piezas salen al azar y repetidas. Un mismo `id` llegó a salir 517 veces en 3.000 consultas.

También encontré un campo que no estaba documentado: `distribution`. Indica cómo salen las piezas: parejas (`UNI`), algo sesgadas (`NOR`) o muy sesgadas (`LGN`). En los `LGN` hay piezas que salen 3 veces cada 10.000 consultas. Ahí estaba el problema de verdad.

### 2. ¿Cuándo parar de pedir?

Lo primero que pensé fue una regla: «si llevo X consultas sin pieza nueva, paro». La probé con 20 rompecabezas `LGN`. Con X = 3.000 falló en 2 de los 20, porque una racha sin novedades llegó a durar 3.939 consultas. Con X = 10.000 no fallaba, pero gastaba cinco veces lo necesario.

La respuesta estaba en el propio servicio. Enviar la solución es barato (4 ms) y un `ok:false` no penaliza: 300 seguidos no lo frenaron. Así que envío cada vez que la colección no tiene huecos, y el servicio me dice cuándo parar. Esta regla quedó a menos del 1% del mínimo posible y no falló nunca.

### 3. ¿Uno tras otro o varios a la vez?

Mi hipótesis era que varios a la vez ganarían poco, un 3–5%. El límite parecía ser el servicio, y cada rompecabezas necesita las mismas consultas.

La medición no la confirmó: con 3 a la vez resolví un 68% más que de uno en uno. Faltaba el efecto del corte. Uno tras otro, un `LGN` caro bloquea a todos los que vienen detrás. Varios a la vez, los baratos terminan mientras el caro sigue, y lo que se pierde al cortar son sobre todo los caros. Probé de 3 a 24 a la vez, y el mejor fue 8.

La primera corrida de esta prueba no mostraba ganancia. Encontré dos causas: un fallo en mi script y un servicio que llevaba horas encendido y había bajado de unas 214 a unas 100–138 peticiones/s. Con el script corregido y el servicio recién reiniciado, la ganancia apareció. El desgaste del servicio sigue siendo el mayor riesgo que no he medido a fondo.

### 4. Construirlo en pasos pequeños

Escribí el cliente en PRs de menos de 300 líneas, cada uno con sus pruebas: primero el estado de un rompecabezas, luego las llamadas HTTP, el jefe, los meseros y el corte. Para que una prueba contara, la rompía a propósito y comprobaba que fallara.

Al moverlo de pieza en pieza, las pruebas encontraron dos problemas:

- Con los turnos llevados por índice, al sacar una mesa resuelta el siguiente perdía su turno. Lo cambié por una cola que rota.
- Un mesero que pedía trabajo justo después de un `ok:true` veía cero mesas, mientras se abría la de reemplazo, y se iba para siempre. Ahora espera.

### 5. Lo que solo apareció contra el servicio real

**Una carrera entre un 404 y un `ok:true`.** La primera corrida real se cayó en el cierre y dejó 5 sesiones abiertas. El servicio cierra la sesión al procesar el envío, y el 404 de otro mesero en la misma mesa puede llegar antes que la respuesta `ok:true`. El jefe sacaba la mesa dos veces. Escribí una prueba que reproducía el error exacto y después lo corregí.

**Cortar a tiempo sin romper nada.** Al cancelar lo que está en vuelo, un envío cortado dejaba la mesa marcada como «enviando» para siempre. Además, un `/start` cortado podía abrir una sesión en el servicio sin que el cliente se enterara. Las dos cosas están resueltas y probadas.

**El cierre era más largo de lo que calculé.** Había puesto un tope de 60 s para terminar las mesas a medias, deducido de un solo `LGN` largo. En la medición, el peor cierre tardó 57,4 s, porque quedaban 8 mesas repartiéndose los meseros. Lo subí a 120 s.

### 6. La última mejora: concentrar a los meseros al final

Al medir cuánto tarda cada mesa con 8 abiertas, vi que un `UNI` necesita unos 10 s, frente a 1,5 s cuando tiene todos los meseros. Por eso, al cortar siempre quedaban 8 mesas a medias que no contaban.

Para los últimos segundos hacía falta elegir la mesa más cerca de cerrar, y eso se resume en una palabra: **costo**, los pedidos que se espera que falten. Contar los huecos no basta, porque la última pieza suele ser la más rara. Así que estimo también qué tan probable es que el próximo pedido traiga una pieza nueva, a partir de cuántas piezas han llegado una sola vez.

Lo comparé en 6 rondas, alternando con y sin el cambio:

| | Sin final concentrado | Con final concentrado |
|---|---|---|
| Resueltos por ventana | 7,67 | 11,0 |
| Resueltos en los últimos 4 s | 0,83 | 2,83 |
| Cierre | 33,5 s | 25,2 s |

Ganó en las 6 rondas. Miro sobre todo los últimos 4 s porque es el único tramo donde las dos versiones hacen algo distinto. Ahí la mejora es de unos 2 rompecabezas por ventana. El resto de la diferencia del total es ruido del sorteo de mesas.

## Lo que no sé todavía

- **Cómo rinde con el servicio desgastado.** Todas mis mediciones del cliente se hicieron en una tarde, con el servicio en un solo estado.
- **Si 2 o 6 s de final rinden más que 4.** Solo probé 4.
- **Si las sesiones caducan solas.** No lo medí.
- **El ruido entre corridas es grande.** Con la misma configuración y sin el final concentrado, el resultado varió de 4 a 11. Por eso comparo siempre en rondas alternadas y no con una sola corrida.
