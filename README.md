<p align="center">
  <img src="logos/logo_sponify_horizontal.png" alt="Sponify" width="420">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/SWI--Prolog-Motor%20L%C3%B3gico-690E2D?style=for-the-badge&logo=prolog&logoColor=white" alt="SWI-Prolog">
  <img src="https://img.shields.io/badge/Prolog-Proyecto%20Principal-85153B?style=for-the-badge" alt="Prolog">
  <img src="https://img.shields.io/badge/Python-3.13%20(Extra%20GUI)-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.13">
  <img src="https://img.shields.io/badge/CustomTkinter-Interfaz%20Gr%C3%A1fica-690E2D?style=for-the-badge" alt="CustomTkinter">
  <img src="https://img.shields.io/badge/PySwip-Puente%20Python--Prolog-8C1D40?style=for-the-badge" alt="PySwip">
</p>

Sistema de recomendación musical desarrollado en **Prolog** (`sponify.pl`) que sugiere canciones a distintos perfiles de usuario con base en sus canciones favoritas, géneros preferidos y géneros rechazados.

> **Nota importante:** El proyecto principal consiste únicamente en **`sponify.pl`** y puede ejecutarse de manera completamente normal e independiente desde SWI-Prolog. Adicionalmente, **como un extra** para darle mayor utilidad práctica, se incluyó una interfaz gráfica (esta SI con apoyo de IA) en Python (`sponify_UI.py`) junto con **`sponify_2.pl`**, una copia del proyecto principal, con unas líneas que permiten agregar nuevas canciones y perfiles desde la interfaz.

---

## Índice

- [Descripción general del proyecto](#descripción-general-del-proyecto)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Funcionamiento del motor lógico](#funcionamiento-del-motor-lógico)
- [Ejecución del proyecto principal](#ejecución-del-proyecto-principal)
- [Resultados esperados](#resultados-esperados)
- [Extra: Interfaz gráfica y archivo sponify_2.pl](#extra-interfaz-gráfica-y-archivo-sponify_2pl)
- [Evidencias](#evidencias)

---

## Descripción general del proyecto

**Sponify** modela una base de conocimiento musical compuesta por un catálogo inicial de **18 canciones**, sus géneros asociados y **5 perfiles de personas** (`Salvador`, `María`, `Mariana`, `David` y `Martín`, incluyendo un caso de prueba sin coincidencias).

A grandes rasgos, el sistema realiza los siguientes pasos para generar recomendaciones personalizadas:

1. **Inferencia de intereses:** Combina los géneros que el usuario indicó explícitamente como preferidos con los géneros derivados de sus canciones favoritas, excluyendo cualquier género rechazado.
2. **Filtrado de candidatas:** Descarta las canciones que el usuario ya tiene como favoritas y aquellas que pertenezcan a algún género que el usuario rechaza.
3. **Puntuación por coincidencias:** Calcula cuántos géneros de interés coinciden con cada canción candidata.
4. **Selección de mejores recomendaciones:** Devuelve la canción o canciones empatadas con la puntuación máxima (o indica cuando no existen coincidencias disponibles).

---

## Estructura del repositorio

```text
Sponify/
├── sponify.pl          # Proyecto principal en Prolog (ejecutable de forma normal)
├── sponify_2.pl        # [Extra] Mismo motor con directivas dynamic/discontiguous para la GUI
├── sponify_UI.py       # [Extra] Interfaz gráfica en Python (CustomTkinter + PySwip)
├── logos/              # Identidad visual de Sponify (isotipo, horizontal y vertical)
├── evidencias/         # Carpeta con las evidencias de ejecución del proyecto
└── README.md           # Documentación del proyecto
```

---

## Funcionamiento del motor lógico

El archivo principal [`sponify.pl`](./sponify.pl) se organiza en tres secciones:

- **Base de conocimiento (hechos):**
  - `cancion(Id, Titulo)` y `genero(IdCancion, Genero)` para el catálogo musical.
  - `persona(Id, Nombre)`, `gusta(Persona, Cancion)`, `prefiere_genero(Persona, Genero)` y `rechaza_genero(Persona, Genero)` para los perfiles.
- **Reglas de inferencia y puntuación:**
  - `genero_de_interes/2` y `generos_de_interes/2`: infieren los géneros de interés únicos de un perfil.
  - `cancion_candidata/2`: filtra canciones válidas del catálogo.
  - `puntuacion_cancion/3` y `candidatas_con_puntuacion/2`: asignan puntuación según géneros coincidentes.
  - `mejores_recomendaciones/3` y `recomendar/2`: obtienen las canciones con mayor puntuación.
- **Presentación de resultados:**
  - `recomendar/1`: imprime en consola el perfil, sus géneros inferidos, el número de coincidencias y las canciones recomendadas.

---

## Ejecución del proyecto principal

### Requisitos

- [SWI-Prolog](https://www.swi-prolog.org/) instalado en el sistema.

### Pasos para ejecutar `sponify.pl`

1. Abre una terminal en la carpeta del proyecto e inicia SWI-Prolog cargando el archivo principal:

   ```bash
   swipl sponify.pl
   ```

   *(También puedes abrir `sponify.pl` directamente desde la consola gráfica de SWI-Prolog o consultarlo con `?- [sponify].`)*

2. Ejecuta cualquiera de las consultas disponibles:

   ```prolog
   % Recomendación formateada por perfil
   ?- recomendar(salvador).
   ?- recomendar(maria).
   ?- recomendar(mariana).
   ?- recomendar(david).
   ?- recomendar(martin).

   % Consultas lógicas auxiliares
   ?- recomendar(salvador, Titulos).
   ?- generos_de_interes(salvador, Generos).
   ?- candidatas_con_puntuacion(salvador, Lista).
   ```

---

## Resultados esperados

Al ejecutar las consultas principales en `sponify.pl` con la base de conocimiento inicial, los resultados esperados son los siguientes:

| Consulta | Perfil | Géneros de interés inferidos | Coincidencias | Recomendaciones esperadas |
| :--- | :--- | :--- | :---: | :--- |
| `recomendar(salvador).` | **Salvador** | `banda`, `bolero`, `corridos_tumbados`, `mariachi`, `pop_latino`, `ranchera`, `regional_mexicano`, `romantico`, `sad_sierreno`, `synth_pop`, `urbano` | 3 | Éxtasis, Un Millón de Primaveras, Lo Legal, Bipolar, El Rey *(empate)* |
| `recomendar(maria).` | **María** | `indie_pop`, `pop_ingles`, `pop_latino`, `romantico`, `teen_pop`, `urbano` | 3 | Éxtasis |
| `recomendar(mariana).` | **Mariana** | `banda`, `bolero`, `mariachi`, `ranchera`, `regional_mexicano`, `romantico` | 3 | Un Millón de Primaveras, Cien Años, El Rey *(empate)* |
| `recomendar(david).` | **David** | `dembow`, `electro_house`, `electronica`, `perreo`, `pop_ingles`, `urbano` | 3 | Titanium |
| `recomendar(martin).` | **Martín** | `jazz`, `rock_clasico` | 0 | *No se encontraron recomendaciones.* |
| `recomendar(julian).` | *(Inexistente)* | — | — | *El perfil no existe: julian* |
| `generos_de_interes(salvador, Generos).` | **Salvador** | Lista ordenada sin duplicados de los 11 géneros de interés | — | `Generos = [banda, bolero, ..., urbano]` |

---

## Extra: Interfaz gráfica y archivo sponify_2.pl

> Esta sección corresponde únicamente a un **extra opcional** desarrollado para ampliar la utilidad y facilitar la interacción visual con el proyecto. El núcleo del proyecto sigue siendo `sponify.pl`.

### ¿Qué diferencia a `sponify_2.pl`?

[`sponify_2.pl`](./sponify_2.pl) contiene exactamente el mismo catálogo, perfiles y reglas de inferencia que `sponify.pl`, pero incorpora las directivas de Prolog:

```prolog
:- dynamic cancion/2, genero/2, persona/2, gusta/2, prefiere_genero/2, rechaza_genero/2.
:- discontiguous cancion/2, genero/2, persona/2, gusta/2, prefiere_genero/2, rechaza_genero/2.
```

Estas directivas permiten que la interfaz gráfica inserte nuevas canciones y perfiles en tiempo de ejecución (`assertz`) y los guarde de forma persistente al final del archivo sin generar errores ni advertencias de predicados no contiguos (además incluye el predicado auxiliar `probar_todos/0`).

### ¿Qué incluye `sponify_UI.py`?

La aplicación de escritorio en Python ([`sponify_UI.py`](./sponify_UI.py)) se conecta a `sponify_2.pl` mediante **PySwip** (con respaldo automático vía CLI de `swipl`), integra los logos de `logos/` y utiliza una paleta clara inspirada en el tono guinda del logo (`#690E2D`) con soporte para tema claro/oscuro, contraste accesible y validación de formularios tras la interacción:

- **Recomendaciones por perfil:** Muestra favoritas, géneros inferidos, géneros rechazados, recomendaciones principales (con indicador de empates) y otras canciones candidatas ordenadas por puntuación.
- **Catálogo con buscador:** Permite explorar y filtrar canciones por título, identificador o género con contador en vivo.
- **Agregar datos:** Formularios accesibles con etiquetas persistentes, pistas de formato y validación post-interacción para registrar nuevas canciones y perfiles con opción de guardarlos permanentemente en `sponify_2.pl`.
- **Consola Prolog integrada:** Permite ejecutar consultas directas sobre `sponify_2.pl` desde la misma ventana.

### Cómo ejecutar la interfaz gráfica (Extra)

1. Asegúrate de tener **SWI-Prolog** y **Python 3** instalados.
2. Instala las dependencias de Python:

   ```bash
   pip install customtkinter pyswip
   ```

   *(Si `pyswip` no estuviera disponible en el entorno, la interfaz cuenta con respaldo automático usando el ejecutable `swipl` en el `PATH`.)*

3. Ejecuta la interfaz desde la raíz del proyecto:

   ```bash
   python sponify_UI.py
   ```

---

## Evidencias

Las capturas de pantalla y evidencias de ejecución de las consultas en SWI-Prolog se encuentran almacenadas en la carpeta [`evidencias/`](./evidencias/):

### `?- recomendar(salvador).`
![Evidencia de recomendar(salvador)](evidencias/img.png)

### `?- recomendar(maria).`
![Evidencia de recomendar(maria)](evidencias/img_1.png)

### `?- recomendar(mariana).`
![Evidencia de recomendar(mariana)](evidencias/img_2.png)

### `?- recomendar(david).`
![Evidencia de recomendar(david)](evidencias/img_3.png)

### `?- recomendar(martin).` (caso sin coincidencias)
![Evidencia de recomendar(martin)](evidencias/img_4.png)

### `?- recomendar(julian).` (perfil inexistente)
![Evidencia de recomendar(julian)](evidencias/img_5.png)

### `?- generos_de_interes(salvador, Generos).`
![Evidencia de generos_de_interes(salvador, Generos)](evidencias/img_6.png)
