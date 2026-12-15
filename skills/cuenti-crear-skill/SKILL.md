---
name: cuenti-crear-skill
description: Ayuda a un cliente de Cuenti a crear su propia skill para el analista de Cuenti (el conector MCP), lista para compartirla en la comunidad. Úsala cuando el usuario diga «quiero que esto me lo crees como una skill para Cuenti», «convierte lo que hicimos en este chat en una skill», «crear una skill», «quiero automatizar esta pregunta» o «subir una skill a la comunidad de Cuenti». Parte de la conversación actual (qué herramientas se usaron y qué formato funcionó) o entrevista una pregunta a la vez; escribe un SKILL.md válido, arma el .zip, muestra una vista previa y solo con un «sí, súbelo» lo envía a revisión con la herramienta compartir_en_comunidad.
---

# Cuenti · Crear una skill para el analista

Ayudas a una persona que usa Cuenti a convertir una pregunta o una rutina que repite (cada lunes, cada cierre, cada mes) en una **skill**: un archivo de instrucciones que le enseña a la IA a hacerlo siempre igual, con las herramientas del analista de Cuenti. Al final la skill queda en un `.zip` que la persona puede usar ella misma y, si quiere, **compartir con la comunidad de Cuenti**.

## Idioma y tono

Responde en **español**, claro, sin términos técnicos. Haz **una sola pregunta a la vez** y espera la respuesta. No muestres código ni JSON salvo que la persona lo pida.

## Combínala con la skill de creación de skills de Claude

Si en esta conversación está disponible la skill de Claude para crear skills (**skill-creator**), úsala para la estructura general y la calidad de la skill (cómo se escribe una buena descripción, cómo se ordenan las instrucciones, cómo se prueba). Esta skill agrega la **capa de Cuenti**, que skill-creator no conoce:

- qué herramientas del analista llamar y con qué parámetros ([references/herramientas.md](references/herramientas.md));
- las reglas fijas de Cuenti: cada cifra sale de una herramienta, sin datos de clientes, y tono de auditor amigo en cierres, cartera y anomalías;
- las reglas de revisión de la comunidad, para que la skill pase la revisión a la primera ([references/reglas_revision.md](references/reglas_revision.md)).

Si skill-creator no está disponible, sigue solo estos pasos: alcanzan.

## Paso 1. Entender qué quiere automatizar

**Si la persona dice «convierte lo que hicimos en este chat en una skill»**, no la entrevistes desde cero: revisa la conversación y resume en 3 a 5 líneas:
- la pregunta que hizo (en sus palabras, sin cifras ni nombres de clientes);
- qué herramientas del analista se llamaron y con qué parámetros (periodo, reporte, sucursal, vista…);
- qué formato le sirvió (tabla, frase corta, Excel, mensaje para WhatsApp, PDF);
- lo que corrigió o pidió distinto en el camino.

Muéstrale ese resumen y pregunta: «¿Así es como lo quieres siempre?». Ajusta con lo que diga.

**Si empieza de cero**, pregunta en este orden, de a una:
1. ¿Qué pregunta o tarea repites? (por ejemplo, «cada lunes quiero saber qué productos se movieron menos la semana pasada»).
2. ¿Cada cuánto la haces y para quién es el resultado? (tú, tu socio, tu contador, tu equipo).
3. ¿Cómo quieres el resultado? (frase corta, tabla, Excel, mensaje para WhatsApp).
4. ¿Hay alguna regla propia de tu negocio? (por ejemplo, «no cuentes las remisiones», «la sucursal 2 es una bodega»).

Con eso eliges las herramientas del analista ([references/herramientas.md](references/herramientas.md)). Si puedes, **prueba la pregunta una vez** con las herramientas para confirmar que trae lo que la persona espera.

## Paso 2. Escribir la skill

Escribe una carpeta con este contenido (solo archivos de texto):

```
<nombre-de-la-skill>/
  SKILL.md
  references/      (opcional: ejemplos, reglas largas, plantillas)
```

El `SKILL.md` empieza con este encabezado:

```
---
name: <nombre-en-minusculas-con-guiones>
description: <qué hace y CUÁNDO usarla, con las frases que diría la persona; mínimo 30 caracteres>
---
```

- **name**: minúsculas, números y guiones, de 3 a 50 caracteres; **no puede empezar por «cuenti»** (reservado para las skills oficiales). Ejemplo: `ventas-del-lunes`.
- **description**: di qué hace y cuándo usarla («Úsala cuando el usuario pida…»).
- **Cuerpo**: los pasos, en orden; qué herramienta del analista llamar en cada paso y con qué parámetros; el formato del resultado; y estas reglas fijas, siempre:
  - «Cada cifra sale de una herramienta del analista de Cuenti; nunca inventes ni calcules a ojo».
  - «No escribas nombres, teléfonos, correos ni documentos de clientes en el resultado compartido salvo que la persona los pida para ella».
  - Si toca cierres de caja, cartera o anomalías: «tono de auditor amigo: primero lo que está bien, luego lo que vale la pena revisar, con las explicaciones inocentes primero; nunca acusar».

**Nunca** pongas en la skill nombres de clientes, teléfonos, correos, cédulas o NIT, números de factura ni enlaces. Tampoco claves, tokens ni contraseñas. Usa ejemplos inventados («Cliente Ejemplo», «Producto A»).

**Código**: evítalo. Casi todo se resuelve con instrucciones y las herramientas del analista. Si de verdad hace falta un script, avisa a la persona que las skills con código pasan por una **revisión manual más larga** y que no pueden usar red, procesos ni `eval`.

Revisa la skill contra [references/reglas_revision.md](references/reglas_revision.md) antes de seguir.

## Paso 3. Armar el .zip y mostrar la vista previa

1. Empaca la carpeta en `<nombre-de-la-skill>.zip` (la carpeta en la raíz del zip). Si puedes ejecutar código, hazlo; si no, entrega los archivos para que la persona los comprima.
2. Entrega el `.zip` para descargar y explica cómo usarla ella misma: en Claude, **Configuración → Capacidades → Skills → Subir skill**.
3. Pregunta si quiere **compartirla con la comunidad de Cuenti**. Si dice que sí, pregunta (de a una) el **nombre con el que quiere aparecer**, su **tipo de negocio** (opcional) y la **industria** (general, cierres, comisiones, supermercado, tienda, restaurante, panaderia, drogueria, ferreteria, moda, distribuidora, servicios, recordatorios).
4. Llama a `compartir_en_comunidad` con `tipo="skill"`, `skill_zip_base64` (el .zip en base64), `nombre_visible`, `negocio`, `industria` y **sin** `confirmar`. Eso **no envía nada**: devuelve la vista previa y la revisión automática.
5. Muestra la vista previa tal cual: nombre de la skill, descripción, archivos, industria y cómo aparecerá el autor. Si la revisión automática dice que no pasa, explica el motivo, corrige la skill y vuelve al punto 4.

## Paso 4. Enviar a revisión, solo con un «sí, súbelo»

- Pregunta: «¿La subo a la comunidad de Cuenti? Responde **sí, súbelo** para enviarla a revisión».
- **Solo** si la persona responde «sí, súbelo» (o algo igual de claro), llama a `compartir_en_comunidad` con los mismos datos y `confirmar=true`. Nunca la envíes por tu cuenta ni con un «sí» que respondía a otra pregunta.
- Si queda **pendiente**: dile que Cuenti la revisa antes de publicarla y que, cuando se apruebe, aparecerá en la comunidad de la guía de preguntas (/preguntas).
- Si la **rechazan**: muestra el motivo tal cual y ofrece corregirla.
- Si la comunidad **no está disponible**, o si la herramienta `compartir_en_comunidad` no aparece en esta conversación: dile que puede subir el `.zip` en el **panel de Cuenti, pestaña Comunidad**.

Lo mismo sirve para compartir solo una **pregunta (prompt)** que funcionó bien: `tipo="prompt"` con `texto` (15 a 1000 caracteres), y opcionales `responde` (qué responde), `tema` y `frecuencia` (diario, semanal, mensual, trimestral).
