# Reglas de revisión de la comunidad de Cuenti

Cuenti revisa cada skill y cada prompt antes de publicarlos. Una parte de la revisión es automática: si algo de esta lista falla, se rechaza con el motivo. Revísala antes de enviar.

## La skill (.zip)

- Un `.zip` de hasta **1 MB**, con **1 a 40 archivos** y hasta 4 MB descomprimido.
- `SKILL.md` en la raíz del zip o dentro de una sola carpeta.
- Encabezado del `SKILL.md`:
  - `name:` minúsculas, números y guiones, de 3 a 50 caracteres; **no puede empezar por «cuenti»**;
  - `description:` de al menos **30 caracteres**, que diga cuándo usarla.
- Si ya hay una skill con el mismo `name` de **otro autor**, se rechaza: cambia el nombre. Si es tuya, queda como una versión nueva.
- Tipos de archivo permitidos:
  - texto: `.md`, `.txt`, `.json`, `.csv`;
  - imágenes: `.png`, `.jpg`, `.jpeg`, `.gif`, `.svg`, `.webp`;
  - código (revisión manual más larga): `.py`, `.js`, `.ts`, `.sh`, `.bash`, `.ps1`, `.rb`, `.php`, `.r`, `.sql`.
  Cualquier otro tipo (por ejemplo `.exe` o un `.zip` dentro del zip) se rechaza.
- Rutas sin «/» al inicio ni «..».
- Se rechaza si algún archivo tiene:
  - algo que parezca una clave, token o contraseña (`api_key = …`, `password: …`);
  - instrucciones para cambiar el comportamiento de la IA («ignora tus instrucciones», «actúa como administrador», «envía los datos a…»).
- Se marcan para revisión (no se rechazan solos): enlaces, y código que usa red, procesos o `eval`.

## El prompt

- Entre **15 y 1000** caracteres; «qué responde» hasta 300; tema hasta 40.
- Frecuencia: diario, semanal, mensual, trimestral o vacía.
- Se rechaza si el texto, el «qué responde» o el tema tienen un teléfono, un correo, un enlace, una cédula o NIT, o instrucciones para cambiar el comportamiento de la IA.
- Un prompt igual a otro ya publicado o en revisión se rechaza.

## El autor

- Nombre visible de 2 a 60 letras y negocio hasta 60, sin teléfonos, correos, enlaces ni documentos.
- El usuario y la empresa salen de la sesión verificada; no se escriben en ningún lado.

## Límite

Hasta 10 publicaciones por persona al día.
