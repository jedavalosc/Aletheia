# Casos

Un caso es un texto en profundidad sobre un problema. Se publica aparte de las ediciones semanales, en `/{país}/{idioma}/casos/` (D83).

**Este repositorio es público: un borrador subido aquí ya está publicado.** Los borradores se trabajan fuera. Un caso entra al repositorio cuando el editor lo aprueba.

## Archivos

```
app/casos/<dirección>/        minúsculas, números y guiones; es la dirección de la página
  caso.yaml
  caricatura.jpg              1600 × 900
  es.md, pt.md, en.md         al menos uno
```

`caso.yaml`:

```yaml
pais: PE                      # BR, PE, BO, AR o XW (internacional: aparece en todos los países)
estado: publicado             # cualquier otro valor deja el caso fuera del sitio
publicado_el: 2027-01-05
actualizado_el: 2027-01-12    # opcional
aprobado_por: Nombre del editor
```

Cada texto empieza con una cabecera y sigue en Markdown, sin HTML:

```markdown
---
titulo: El hallazgo en menos de doce palabras
resumen: Dos oraciones.
alt: Descripción de la caricatura, con sus diálogos.
pie: Opcional. Sirve para traducir el diálogo de la caricatura.
---
Primer párrafo.

*Derecho administrativo*

## ¿Pregunta de la sección?
```

Una línea en cursiva justo antes de un título de sección se muestra como el campo de esa sección. El índice lateral se arma con los títulos.

## Comportamiento

- La pestaña "Casos" aparece en un país cuando tiene al menos un caso publicado, propio o internacional. El más reciente abre también la portada.
- Si un caso no está en el idioma del lector, la lista lo muestra en el idioma en que existe y lo avisa.
- Un caso con errores se deja fuera y se registra, para que nunca tumbe el sitio. Las pruebas sí fallan (`tests/test_cases.py`).
- Cada caso tiene una conversación que responde solo con su texto (D88). Sus primeras preguntas sugeridas son los títulos de sección que terminan en "?". La sección de opinión debe llamarse "La mirada de Aletheia" (en portugués "O olhar da Aletheia", en inglés "Aletheia's view"): así la conversación la rotula como opinión.
