# Argentina

Perfil `AR` en `app/countries.py`; configuración en `app/seed/argentina.py`; sección `/ar/` del sitio.
Zona horaria: America/Argentina/Buenos_Aires (ART, UTC−3). Crónica escrita en español y traducida a portugués e inglés.

## Ejes (hipótesis)

1. **Oficialismo libertario / peronismo** (principal). Quién está en cada campo: `app/seed/actores_ar.json` (D81).
2. **AMBA / interior** (territorial, no se estima): CABA y GBA (incluida La Plata) = −1; el resto = +1.
3. **Ortodoxia de mercado / heterodoxia** (secundario, inactivo).
4. **Agenda de derechos / agenda conservadora** (candidato, inactivo).

## Fuentes

30 medios para ingesta (19 del AMBA, 11 del interior) y dos públicos (Radio Nacional, TV Pública). No hay
agencia estatal desde el cierre de Télam; la voz oficial es el Boletín Oficial.

**Verificación del 17/12/2026** (`feeds-check` en GitHub Actions): 24 medios con fuente utilizable. Sin fuente por ahora: Página/12, Tiempo Argentino, Chequeado, Radio Mitre, La Voz del Interior, El Litoral, Misiones Online. Se pueden sumar con una URL de feed o sitemap que funcione.

## Contexto (dic. 2026)

- La Libertad Avanza ganó las legislativas del 26 de octubre de 2025 con más del 40% (Chequeado, Infobae).
- Sesiones extraordinarias de diciembre de 2026: Presupuesto 2027, reforma electoral sin PASO, Ley Malvinas
  (Infobae, 30/11/2026).

## Brechas de datos

Radio del interior, canales provinciales, X, YouTube, streaming y TikTok.

## Preguntas abiertas para el editor

- ¿Los polos del eje principal ordenan la cobertura? Se revisa con el primer índice de medios (paso 5).
- ¿Qué fuentes de `feeds_ar.json` responden desde GitHub Actions? (flujo `feeds-check`).
- Contexto: cada línea de `CONTEXT` lleva fuente y fecha y está marcada `verificado: False` hasta su revisión.
- Colores de polos: CIELAB L* 44, croma 22, sin colores partidarios; falta la prueba ciega de lectura.
