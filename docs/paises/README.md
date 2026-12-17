# Países de Aletheia News

Un solo sitio con una sección por país (D62): `/br/`, `/pe/`, `/bo/`, `/ar/`, cada una en portugués,
español e inglés. Un servicio de Render, una base Neon, un chat y un panel editorial con selector de país.

| País | Perfil | Configuración | Fuentes | Términos cargados | Idioma de origen |
|---|---|---|---|---|---|
| Brasil | `app/countries.py` (BR) | `app/seed/brasil.py` | `feeds_br.json` (verificadas) | `loaded_terms_br.json` | pt |
| Perú | PE | `app/seed/peru.py` | `feeds_pe.json` (17 medios verificados) | `loaded_terms_pe.json` | es |
| Bolivia | BO | `app/seed/bolivia.py` | `feeds_bo.json` (9 medios verificados) | `loaded_terms_bo.json` | es |
| Argentina | AR | `app/seed/argentina.py` | `feeds_ar.json` (24 medios verificados) | `loaded_terms_ar.json` | es |

## Activar un país nuevo

1. **Verificar las fuentes.** Actions → `feeds-check` → Run workflow (o se corre solo en el PR que toque
   `feeds_*.json`). Quitar de `feeds_XX.json` las fuentes que fallen y anotar el motivo en `_nota`.
2. **Revisar y firmar la configuración** (ejes, polos, medios, exclusiones, contexto) en el archivo del país
   y en el panel (`/admin/pais/PE`). Los ejes son hipótesis; el contexto está marcado `verificado: False`.
3. **Recolectar.** Variable de repositorio `COLLECT_COUNTRIES` = `["BR","PE","BO","AR"]`. Conviene recolectar
   al menos dos semanas antes de la primera edición: los feeds guardan pocas entradas.
4. **Pipeline semanal.** Variable `PIPELINE_COUNTRIES` = `["BR","PE"]`, etc. Cada país corre como un job
   aparte, uno detrás de otro, y gasta su propio presupuesto de Kimi (el mismo tope por corrida que Brasil).
5. **Publicar.** Aprobar la primera edición en el panel y sumar el país a `SITE_COUNTRIES` en Render.

Hasta el paso 3, el país no consume nada. Hasta el paso 5, no aparece en el sitio público.
