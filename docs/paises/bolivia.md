# Bolivia

Perfil `BO` en `app/countries.py`; configuración en `app/seed/bolivia.py`; sección `/bo/` del sitio.
Zona horaria: America/La_Paz (BOT, UTC−4). Crónica escrita en español y traducida a portugués e inglés.

## Ejes (hipótesis)

1. **Gobierno / oposición** (principal desde el 29/12/2026, D81). Reemplaza a masismo / antimasismo. La oposición
   es diversa: Lara, Quiroga, Doria Medina y los seguidores de Morales.
2. **Occidente andino / oriente** (territorial, no se estima): LP, OR, PT = −1; SC, BE, PA, TJ = +1;
   Cochabamba y Chuquisaca quedan fuera del eje.
3. **Reformas de mercado / Estado y organizaciones sociales** (secundario, inactivo).
4. **Agenda indígena originaria / urbana** (candidato, inactivo).

Quién está en cada campo: `app/seed/actores_bo.json`.

## Fuentes

18 medios para ingesta y dos oficiales (ABI, Bolivia TV). Página Siete cerró en 2023.

**Verificación del 17/12/2026** (`feeds-check` en GitHub Actions): 9 medios con fuente utilizable. Sin fuente por ahora: La Razón (Bolivia), Los Tiempos, Correo del Sur, El Potosí, El País (Tarija), Visión 360, Unitel, Erbol, Radio Fides, ABI (agencia estatal). Se pueden sumar con una URL de feed o sitemap que funcione.

Bolivia es el país más flaco: faltan Los Tiempos, La Razón, Unitel, Visión 360 y Erbol. Con 9 medios el índice de posiciones y los puntos ciegos serán poco estables; conviene buscar sus feeds antes de la primera edición.

## Contexto (dic. 2026)

- Rodrigo Paz (PDC) ganó la segunda vuelta del 19 de octubre de 2025 frente a Tuto Quiroga; vicepresidente
  Edman Lara (eju.tv, proclamación del TSE).
- Estado de excepción desde el 20 de junio de 2026 por bloqueos; el DS 5707 lo extendió al 17 de diciembre
  (Infobae, 17/12/2026).
- Oposición: Tuto Quiroga (Alianza Libre), Samuel Doria Medina (Unidad Nacional) (Visión 360).

## Brechas de datos

Radio comunitaria y sindical en aimara, quechua y guaraní; grupos de WhatsApp y Facebook.

## Preguntas abiertas para el editor

- ¿Los polos del eje principal ordenan la cobertura? Se revisa con el primer índice de medios (paso 5).
- ¿Qué fuentes de `feeds_bo.json` responden desde GitHub Actions? (flujo `feeds-check`).
- Contexto: cada línea de `CONTEXT` lleva fuente y fecha y está marcada `verificado: False` hasta su revisión.
- Colores de polos: CIELAB L* 44, croma 22, sin colores partidarios; falta la prueba ciega de lectura.
