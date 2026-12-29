# Guion del simulador de Alexa, F-01 a F-11

Dispositivo `vigilante-123456`, 29/12/2026, de 16:00 a 16:05, más una repetición de F-04 a F-06 a las 16:10, America/La_Paz (UTC−04:00). Se usó el simulador de la consola de Alexa en Spanish (US), con las órdenes escritas. Rubén escribió las órdenes y operó la maqueta en la computadora de Alejandro. Rubén integró los datos.

**Resultado: 11 de 11 pasos cumplidos.** Dos de ellos tienen nota (F-05 y F-06).

| Paso | Cumple | Captura | Nota |
|---|---|---|---|
| F-01 | sí | `F-01-a-F-02.png` | La respuesta agrega que en manual un corte solo se registra |
| F-02 | sí | `F-01-a-F-02.png` | Ya estaba en manual: Alexa responde "El dispositivo ya está en modo manual." en lugar de confirmar un cambio |
| F-03 | sí | — | Corte #1 con `bloqueo: false`; no se movió nada |
| F-04 | sí | `F-04-F-07-F-08.png` | |
| F-05 | sí, con nota | — | Ver alcance |
| F-06 | sí, en la repetición | `F-06-repeticion.png` | Ver alcance |
| F-07 | sí | `F-04-F-07-F-08.png` | |
| F-08 | sí | `F-04-F-07-F-08.png` | La alarma estaba sonando y se apagó con la orden |
| F-09 | sí | `F-09-a-F-11.png` | |
| F-10 | sí | — | `cortes` siguió en 2 con el láser apagado |
| F-11 | sí | `F-09-a-F-11.png` | Barrera libre 0,3 s después del encendido, según las horas de las lecturas |

Las respuestas completas de Alexa están en [`resultados.csv`](resultados.csv). Los cambios de estado que respaldan cada paso están en [`eventos-dynamodb.csv`](eventos-dynamodb.csv).

## Alcance

- **No hay registro del monitor de esta sesión**, porque no se guardó. Por eso esta carpeta no tiene `sha256-monitor.txt`. La evidencia son las capturas y `eventos-dynamodb.csv`, que resume las lecturas `seq` 129 a 206 y 224 a 243 consultadas a `vigilante-reportes`.
- **F-05 cumple el estado esperado, pero no prueba que el corte cierre la puerta.** El PIR ya la había cerrado 3 s antes del corte (16:01:36, `seq` 145; corte #2 a las 16:01:40, `seq` 147). El cierre causado por el corte se comprueba en ALE-L02 (10/10).
- **F-06:** en el primer recorrido no se hizo la pregunta, así que se repitió. En la repetición, la alarma la activó la nube por detecciones del PIR (3 en 12 s, con máximo 3 en 1 min; `seq` 239), no el láser. El único corte de la repetición (16:09:56, `seq` 228) ocurrió en manual, 6 s antes de pasar a automático, y solo se contó. Alexa atribuyó bien la alarma a la nube. Según las lecturas, la alarma se apagó sola a los 30,0 s en los dos casos: de 16:01:39,995 a 16:02:09,995 en el primer recorrido, y de 16:10:18,927 a 16:10:48,911 en la repetición. En ambos el modo siguió en `bloqueo`.
- Las órdenes se escribieron sin tildes ("apaga el laser") y Alexa las reconoció bien. Son órdenes de texto en el simulador, no voz real.
- Cada captura agrupa varios pasos; la tabla indica cuál corresponde a cada uno. Las capturas están recortadas para no mostrar identificadores de la skill ni del usuario.
- Los tiempos salen de las lecturas guardadas, no de un cronómetro.

## Archivos

- `resultados.csv`: respuesta real de Alexa, efecto observado, resultado y captura de cada paso.
- `eventos-dynamodb.csv`: cambios de estado de la sesión, con su `origen` y su `seq`.
- `F-01-a-F-02.png`, `F-04-F-07-F-08.png`, `F-06-repeticion.png` y `F-09-a-F-11.png`: capturas del simulador.
- `analisis-final.json`: resumen por paso, con los `seq` que respaldan cada uno.
