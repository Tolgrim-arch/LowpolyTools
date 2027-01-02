# LowpolyTools

LowpolyTools es una herramienta de línea de comandos y un plugin con SKILLS para que agentes de IA (Claude Code, Gemini CLI, Codex y otros) creen personajes low-poly de estilo anime. Los personajes salen listos para usarse en videos de YouTube, Instagram y TikTok: con esqueleto, animaciones, expresiones y boca que se mueve al hablar.

![Tres de los personajes de ejemplo saludando: sushi_ben, kai y ember](docs/images/personajes.png)

*Los tres saludan con la misma animación. De izquierda a derecha: `sushi_ben`, recreado desde una imagen; `kai`, diseñado solo con palabras; y `ember`, recreado desde dos imágenes.*

**Versión actual: 0.17.0.** [Qué sabe hacer](#qué-sabe-hacer) · [Instalación](#instalación) · [Uso](#uso) · [Evolución](#evolución) · [Qué falta por probar](#qué-falta-por-probar)

## Cómo funciona

1. El agente mide la imagen de referencia y guarda una ficha: tamaño de la cabeza y el cuerpo, posición de ojos, boca y mentón, mechones y colores. También puede partir de una descripción.
2. Describe el personaje en un archivo de Python, con las piezas que ofrece la herramienta.
3. LowpolyTools lo construye en Blender, lo renderiza junto a la referencia y lo somete a una revisión.
4. Si la revisión no pasa, no se entrega. Si pasa, se obtienen un `.glb`, un `.blend` y un `expressions.json`.

## Qué sabe hacer

### Modelar

- Un cuerpo femenino base, `base_female`: una sola malla con esqueleto y pesos, que se reproporciona con unos pocos números (altura, cabeza, piernas, hombros, busto, cintura, caderas). La ropa se corta del propio cuerpo y se dobla igual que él.
- Una cabeza base que se adapta al dibujo: ojos y boca siempre quedan sobre zonas planas, sin pliegues que los deformen.
- Piezas reutilizables para orejas, cuello, manos, zapatos, mechones de cabello, ropa por capas, alas, colas, cuernos, garras y accesorios.
- Humanoides siempre en T-Pose, con un esqueleto común adaptado a las proporciones de cada personaje.
- Postura y profundidad naturales de lado, aunque la referencia solo muestre el frente.
- `trim` quita los triángulos que nunca se ven en ninguna animación ni pose de prueba.

| Personaje | Triángulos | Huesos |
|---|---|---|
| `sushi_ben` | 2728 | 36 |
| `kai` | 1516 | 20 |
| `ember` | 2869 | 32 |
| `base_female` (cuerpo base) | 896 | 23 |
| `lia` (ejemplo hecho con el cuerpo base) | 1573 | 25 |

![Vistas de ember](examples/ember/review/other_views.png)

### Pintar

- Texturas de colores planos con sombras pintadas y materiales sin iluminación (unlit).
- La cara y todas sus expresiones son siempre pixel art, dibujadas punto a punto sobre planos 2D. No hay opción vectorial, y la revisión rechaza cualquier cara que no lo sea.

### Expresar y hablar

- Ojos y boca en planos separados, que se controlan por su cuenta.
- 8 expresiones de ojos, 12 bocas y 10 estados de ánimo que las combinan.
- La boca se mueve a partir de un texto en español o inglés, o al ritmo de una grabación de ese texto.

![Expresiones de ember en pixel art](examples/ember/review/expressions.png)

### Animar

- 12 animaciones que sirven para cualquier humanoide: `idle`, `walk`, `run`, `wave`, `talk`, `point`, `cheer`, `think`, `no`, `nod`, `bow` y `sit`.
- Movimiento secundario (spring bones y jiggle) en cabello, orejas, colas, busto, glúteos, ropa y accesorios. Se ajustan la rigidez, la elasticidad, la amortiguación, la gravedad y el límite.
- Video vertical, cuadrado u horizontal, con fondo de color o transparente.
- Un [reproductor para three.js](web/lowpoly-character.js), con sombreado toon opcional.

![Poses de prueba de sushi_ben](examples/sushi_ben/review/poses.png)

### Revisar antes de entregar

- Parecido con la imagen: la revisión mide el modelo igual que la referencia, en todas las vistas, y no deja terminar si las proporciones, la cara, la mirada, el pelo o los colores se alejan demasiado. Cada diferencia dice cuánto hay que cambiar. Si algo queda sin medir, lo dice y tampoco deja terminar.
- Más de 20 comprobaciones medidas por personaje: silueta, perfil del cuerpo, barbilla ancha, ropa atravesada o estirada, piezas flotando, pies hundidos en el suelo, triángulos inútiles, píxeles de distinto tamaño o un `.glb` que no se mueve igual que el modelo, entre otras.
- Además, el agente debe mirar los renders y escribir su veredicto. `finish` se niega a entregar mientras falte algo.

## Instalación

### Herramienta de línea de comandos

```bash
git clone https://github.com/Tolgrim-arch/LowpolyTools
cd LowpolyTools
pip install -e ".[blender]"
lowpolytools list
```

- `bpy` es Blender como módulo de Python, y cada versión exige una versión concreta de Python. Se ha probado `bpy` 5.3.1 con Python 3.13.
- Para crear videos hace falta tener instalado `ffmpeg`.

### Plugin para agentes

| Agente | Cómo |
|---|---|
| Claude Code | `/plugin install lowpolytools --marketplace Tolgrim-arch/LowpolyTools` |
| Gemini CLI | `gemini extensions install https://github.com/Tolgrim-arch/LowpolyTools` |
| Codex | Abrir el repositorio: lee `AGENTS.md` y `.agents/plugins/marketplace.json` |

El plugin aporta las SKILLS. La herramienta de línea de comandos se instala aparte, como se indica arriba.

## Uso

### Pedírselo a un agente

> Recrea el personaje de esta imagen con LowpolyTools.

### Usar un personaje que ya existe

```bash
# Video con fondo transparente: saluda y luego habla
lowpolytools animate kai --clip wave,talk --say "¡Hola! Bienvenidos" --out kai.mov

# Video vertical con fondo de color y tu propia grabación
lowpolytools animate ember --clip talk --say "Texto de la grabación" --audio voz.wav --background "#dfe6ea" --out ember.mp4
```

Los modelos entregados están en [`examples/`](examples).

### Crear un personaje

```bash
lowpolytools palette referencia.jpg                          # colores planos principales
lowpolytools measure referencia.jpg --name kai --view front  # ficha de proporciones, rasgos, mechones y colores
lowpolytools trace referencia.jpg --box 0,0,400,600          # recorte ampliado con cuadrícula y contorno por filas
lowpolytools look kai --pose wave@0.4 --view front,face      # render rápido de cualquier vista, pose o momento
lowpolytools trim kai                                        # quita las caras que nunca se ven
lowpolytools springs sushi_ben                               # cuánto se mueven cabello, ropa y partes blandas
lowpolytools review sushi_ben --reference referencia.jpg     # renderiza, mide y abre la revisión
lowpolytools status sushi_ben                                # qué impide todavía la entrega
lowpolytools finish sushi_ben                                # entrega .glb, .blend y expressions.json
```

`lowpolytools clips` muestra las animaciones, y `lowpolytools COMANDO -h` las opciones de cada comando. La guía completa para crear un personaje está en [`skills/lowpoly-character`](skills/lowpoly-character/SKILL.md).

## Evolución

El mismo personaje en el primer intento y ahora:

![sushi_ben en el primer intento, a la izquierda, y en la versión actual, a la derecha](docs/images/antes_despues.png)

| | Primer intento | 0.17.0 |
|---|---|---|
| Construcción | Primitivas unidas | Formas trazadas sobre la referencia |
| Esqueleto y animaciones | Ninguno | Esqueleto humanoide y 12 animaciones |
| Expresiones | Una cara fija | 8 ojos, 12 bocas y 10 estados de ánimo |
| Habla y video | No | Sí |
| Movimiento secundario | No | Sí |
| Control de calidad | No | Obligatorio para entregar |
| Personajes | 1 | 5, uno de ellos el cuerpo base |

| Versión | Qué aportó |
|---|---|
| Primer intento | Un `sushi_ben` hecho con primitivas, sin esqueleto ni expresiones. Se descartó por no parecerse a la referencia. |
| 0.2 | Motor nuevo sobre Blender, texturas pintadas, ojos y boca en planos separados, revisión obligatoria y plugin para tres agentes. |
| 0.3 | Esqueleto, 11 animaciones, habla, video, reproductor web y piezas reutilizables. `kai` se construyó solo con ellas. |
| 0.4 | Limpieza de triángulos, poses de prueba, animación de sentarse, estados de ánimo y ropa por capas que no se atraviesa. |
| 0.4.1 | Mandíbulas y barbillas más finas, orejas con forma real, y ambas cosas medidas en la revisión. |
| 0.5 | Movimiento secundario ajustable: spring bones y jiggle. |
| 0.6 | Pixel art en texturas y cara, varias imágenes de referencia, alas, colas, cuernos y garras, `look`, y ojos y boca que siguen la forma de la cabeza. `ember` fue la prueba. |
| 0.7 | Perfil: postura en S, profundidad creíble de piernas y torso, y rostro visible de lado, todo medido en la revisión. |
| 0.7.1 | Cara con relieve de perfil (frente, nariz, labios y mentón), y cintura, muslos y postura tomados de una lámina de anatomía. |
| 0.8 | Cuerpo femenino base reutilizable y ropa cortada de él; `lia` es el ejemplo. `look` superpone el contorno del modelo a la referencia y muestra cualquier expresión. |
| 0.9 | Cabeza base nueva para todos los personajes: cráneo profundo, nariz como parte de la malla, mentón pequeño y ojos y boca sobre zonas planas. Sustituye a la anterior, que se eliminó. |
| 0.10 | Caras siempre en pixel art: se eliminó el dibujo vectorial, hay un juego completo de ojos, cejas y bocas punto a punto, y la revisión rechaza cualquier otra cara. |
| 0.11 | La cabeza se sostiene en todos los ángulos: mejilla llena en tres cuartos, mandíbula con quiebro, nariz más alta y una boca propia para el perfil. La revisión mira la cabeza girada de ocho formas y rechaza una mejilla hundida. |
| 0.11.1 | `ember` y `sushi_ben` recuperan el peinado de sus referencias sobre la cabeza nueva. Se elimina la regla que obligaba a enseñar la oreja y la mejilla: el pelo sigue la referencia del personaje. |
| 0.12 | Pelo por mechones grandes que nacen de la coronilla (`kit.lock`), en lugar de un casco con puntas; `lia` es el ejemplo. `base_female` y `lia` ya están en `examples/`. |
| 0.12.1 | El cuello entra siempre en el cráneo (`Head.neck`) y la revisión rechaza una cabeza separada del cuello, aunque el pelo lo tape. En la reverencia, la falda de `sushi_ben` ya no atraviesa el abrigo. |
| 0.13 | Cráneos redondeados: la cabeza base cierra en bóveda, con más fondo y la nuca curva, y el pelo se apoya en ella. La revisión rechaza un cráneo plano o poco profundo. |
| 0.13.1 | Coronilla de `base_female` y `lia` redondeada, sin punta ni rendijas entre mechones. |
| 0.14 | La revisión mide el parecido: `measure` saca una ficha de la imagen antes de modelar, y el modelo se compara con ella en todas las vistas, también las propias del personaje. Nada se salta sin avisar. La prueba fue un personaje cabezón que otro agente hizo con cuerpo de adulto. |
| 0.15 | Medición más fina: mide también la mirada (párpados, apertura, blanco del ojo y cejas) y el ancho del cuerpo por alturas, encuentra mejor las caras pequeñas, muestra las dos cabezas al mismo tamaño y dice cuánto cambiar el modelo, en puntos o metros. Con ella se corrigieron los ojos, las cejas y los mechones de `ember`, y los ojos, las cejas y la boca de `sushi_ben`. |
| 0.16 | Medición pieza por pieza: cabeza con pelo y cuernos a cada altura, cara, mandíbula, cada mechón, cejas, ojos, boca, cuello y cuerpo. `look --reference` imprime una tabla con la medida de la imagen, la del modelo y cuánto cambiar. `ember` tiene la mirada entornada, los cuernos en punta y las alas con borde dentado. |
| 0.17 | Mide el cráneo: alto, ancho y fondo. Si la imagen muestra la cabeza sin pelo, lo mide; si el pelo lo tapa, lo estima entre dos límites seguros (la cara que se ve y el contorno del pelo) y lo dice. Lo compara con el cráneo real del modelo, bajo su pelo. |

Cada personaje sirve para encontrar fallos de la herramienta. Todos quedan anotados, con su causa y su solución, en el [registro de fricciones](docs/friction.md) (en inglés).

## Qué falta por probar

- **Instalar el plugin desde GitHub** en Claude Code, Gemini CLI y Codex. Solo se ha probado desde una carpeta local.
- **Que Gemini o Codex creen un personaje por su cuenta.** Todos los ejemplos los hizo Claude.
- **Pruebas automáticas en GitHub.** Hay 55 pruebas, pero se ejecutan a mano con `python -m unittest discover tests`.
- **Diferencias conocidas de `ember`** con su referencia: los mechones laterales algo más anchos que en la vista ortográfica y la cara algo más estrecha bajo los ojos.

## Contenido del repositorio

| Ruta | Qué contiene |
|---|---|
| [`lowpolytools/`](lowpolytools) | El código de la herramienta. Los personajes están en `lowpolytools/characters/`. |
| [`skills/`](skills) | Guías para los agentes: crear, animar y revisar personajes. |
| [`examples/`](examples) | Los personajes entregados y las imágenes de su revisión. |
| [`web/`](web) | El reproductor para three.js. |
| [`docs/friction.md`](docs/friction.md) | Problemas encontrados y qué cambió en la herramienta. |
| [`docs/research/`](docs/research/external-repos.md) | Qué se aprendió de otros proyectos. |

## Créditos y licencia

- `ember` se basa en un modelo de PolinaDev, personaje de Bibcher. El diseño pertenece a sus autores.
- `sushi_ben` recrea un personaje a partir de una imagen de referencia. El diseño pertenece a sus autores.
- El código se publica con la licencia [GPL-2.0](LICENSE).
