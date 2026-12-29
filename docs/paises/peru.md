# Perú

Perfil `PE` en `app/countries.py`; configuración en `app/seed/peru.py`; sección `/pe/` del sitio.
Zona horaria: America/Lima (PET, UTC−5). Crónica escrita en español y traducida a portugués e inglés.

## Ejes (hipótesis)

1. **Fujimorismo / antifujimorismo** (principal). Desde el 28 de julio de 2026 gobierna Keiko Fujimori, así que el
   primer campo es también el oficialismo. Quién está en cada campo: `app/seed/actores_pe.json` (D81).
2. **Lima y Callao / sur andino** (territorial, no se estima): sede en LIM o CAL = −1; ARE, CUS, PUN, APU, AYA, HUV,
   MOQ, TAC = +1; el norte y la Amazonía quedan fuera del eje.
3. **Establishment institucional / antisistema** (secundario, inactivo).
4. **Agenda de valores** (candidato, inactivo).

## Fuentes

27 medios para ingesta (nacionales de Lima, investigación, regionales de Arequipa, Puno, Cusco, La Libertad,
Piura y Loreto) y tres oficiales: Andina, El Peruano, TV Perú. Sin feed candidato: Willax, América Noticias,
Latina Noticias, TV Perú.

**Verificación del 17/12/2026** (`feeds-check` en GitHub Actions): 17 medios con fuente utilizable. Sin fuente por ahora: Perú21, Expreso, Ojo Público, Convoca, Los Andes, Pachamama Radio, Diario del Cusco, La Industria, Andina (agencia estatal). Se pueden sumar con una URL de feed o sitemap que funcione.

## Contexto (dic. 2026)

- JNE proclamó a Keiko Fujimori el 3 de julio de 2026: 50,135% frente a 49,865% de Roberto Sánchez (El Comercio).
- Sánchez calificó de ilegítimo al gobierno el 7 de julio (NODAL).
- Congreso bicameral: 60 senadores, 130 diputados.

## Brechas de datos

Radio regional y comunitaria en quechua y aimara, WhatsApp, Facebook, TikTok.

## Preguntas abiertas para el editor

- ¿Los polos del eje principal ordenan la cobertura? Se revisa con el primer índice de medios (paso 5).
- ¿Qué fuentes de `feeds_pe.json` responden desde GitHub Actions? (flujo `feeds-check`).
- Contexto: cada línea de `CONTEXT` lleva fuente y fecha y está marcada `verificado: False` hasta su revisión.
- Colores de polos: CIELAB L* 44, croma 22, sin colores partidarios; falta la prueba ciega de lectura.
