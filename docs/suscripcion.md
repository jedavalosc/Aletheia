# Suscripción semanal por correo

Los lectores dejan su correo en el sitio, lo confirman y reciben la edición de su país los domingos a las 8:00, hora de ese país (D90). El código está en `app/newsletter.py`.

## Encenderla

1. En Resend, agregar el dominio `aletheia-news.org` y copiar en Cloudflare los registros DNS que indique, sin proxy. Esperar a que aparezca como verificado.
2. En la configuración del dominio en Resend, dejar **apagados** el seguimiento de aperturas y el de clics. La página de privacidad dice que no se mide ninguno.
3. Crear en Resend una clave con acceso completo ("Full access"). La clave de solo envío no alcanza: el sitio también maneja la lista.
4. En Render, `aletheia-news-brasil` → Environment:
   - `RESEND_API_KEY`: la clave. Nunca va en el repositorio ni en un chat.
   - `CONTACT_EMAIL`: un correo que alguien lea. Es público: sale en la página de privacidad y recibe las respuestas de los lectores.
   - `NEWSLETTER_FROM` (opcional): remitente. Por defecto, `Aletheia News <semana@aletheia-news.org>`.
5. En la página de baja de Resend, escribir el texto en español y portugués: es una sola para todos los países.

6. Abrir `/admin/correo`: crea la lista en Resend y, si Resend rechaza algo, muestra el motivo en rojo.

La lista es un segmento de Resend cuyo nombre empieza por "Aletheia", y cada país es un tema ("topic"). No borrar ninguno de ellos en Resend.

Sin `RESEND_API_KEY` y `CONTACT_EMAIL`, el formulario no aparece y no se envía nada.

## Cada semana

En `/admin/correo`, para cada país: revisar la vista previa, enviarse una prueba y tocar "Programar". Nada sale a los suscriptores sin ese clic. Una edición se programa una sola vez. Para cancelar un envío programado, usar Resend.

## Cambiar la clave

Los enlaces de confirmación se firman con la clave: al cambiarla, los que estén pendientes dejan de valer y esos lectores deben suscribirse de nuevo. La lista no se pierde.
