# HOLO-BRIDGE

Juego de puzzles físicos en 2D desarrollado en Python para el proyecto final de Computación Gráfica (Universidad Tecnológica de Pereira).

El jugador dibuja puentes elásticos en tiempo real usando su cámara web (con OpenCV y MediaPipe Hands) o el mouse, para guiar robots desde su nave hasta la puerta de salida a través de 8 niveles.

## Requisitos

- Python 3.11
- Cámara web opcional (compatible con cámaras integradas y DroidCam; también se puede jugar solo con mouse y teclado)

Instalación de dependencias:

```bash
pip install -r requirements.txt
```

## Cómo ejecutar

Desde la terminal:

```bash
python main.py
```

En Windows también se puede abrir haciendo doble clic en `ejecutar_juego.bat`.

## Controles

- **Cámara (mano derecha):** el dedo índice mueve el cursor en los menús. En partida, cerrar la mano, arrastrar y abrir dibuja un puente.
- **Cámara (mano izquierda):** cerrar la mano borra el puente seleccionado y lo devuelve al inventario.
- **Mouse:** clic izquierdo y arrastrar para dibujar un puente; clic derecho para borrar.
- **Teclado:**
  - `Espacio`: lanzar los robots (en acción envía un robot extra).
  - `E`: volver a editar los puentes sin borrarlos.
  - `Z` / `X`: deshacer último puente / limpiar todos.
  - `O`: cambiar la transparencia de la cámara detrás del mapa.
  - `F`: activar o desactivar el efecto espejo.
  - `G`: alternar entre modo de 1 mano y modo de 2 manos.
  - `P` o `Esc`: pausa.
  - `M`: silenciar o activar sonido.
  - `F11`: alternar pantalla completa.

## Archivos principales

- `main.py`: bucle principal, estados del juego y control de fases.
- `player.py`: captura de cámara, detección de manos y trazado de puentes.
- `ball.py`: física de movimiento (MRUA), colisiones y trayectoria predictiva.
- `level.py`: configuración de los 8 niveles, obstáculos y circuitos.
- `ui.py`: menús, interfaz en partida, carga de sprites y audio.
- `save_manager.py`: guardado de progreso y récords en `save_data.json`.

---

Mariano Alejandro Orrego Zapata  
Computación Gráfica, Universidad Tecnológica de Pereira
