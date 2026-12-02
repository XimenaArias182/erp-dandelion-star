"""Tareas asíncronas de la app ventas — W16."""
import logging
from email.utils import formataddr, parseaddr

from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone

logger = logging.getLogger(__name__)


def _generar_pdf_pedido(pedido) -> bytes | None:
    """Genera el comprobante de compra en PDF usando WeasyPrint."""
    try:
        import weasyprint
    except Exception as exc:
        logger.warning(f'[PDF pedido] WeasyPrint no disponible: {exc}')
        return None

    items = pedido.items_snapshot or []
    filas_pdf = []
    for item in items:
        nombre = item.get('nombre', 'Producto')
        cantidad = int(item.get('cantidad', 1))
        precio = item.get('precio', '0.00')
        try:
            subtotal = f'{float(precio) * cantidad:,.2f}'
        except (ValueError, TypeError):
            subtotal = str(precio)
        filas_pdf.append(
            f'<tr>'
            f'<td>{nombre}</td>'
            f'<td class="center">{cantidad}</td>'
            f'<td class="right">${precio}</td>'
            f'<td class="right">${subtotal}</td>'
            f'</tr>'
        )

    detalle_pdf = ''.join(filas_pdf) or '<tr><td colspan="4">Artículos del pedido</td></tr>'
    fecha_str = timezone.localtime(pedido.creado_en).strftime('%d/%m/%Y %H:%M') if getattr(pedido, 'creado_en', None) else timezone.localtime().strftime('%d/%m/%Y %H:%M')

    html_pdf = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<style>
  @page {{ size: letter; margin: 1.8cm; }}
  body {{ font-family: Arial, Helvetica, sans-serif; color: #222; font-size: 13px; line-height: 1.45; }}
  .header {{ background: #1c1c1c; color: #fff; padding: 20px 24px; border-radius: 6px; margin-bottom: 20px; }}
  .header h1 {{ margin: 0; font-size: 20px; color: #d4af37; letter-spacing: 0.5px; }}
  .header p {{ margin: 4px 0 0; font-size: 12px; color: #e0e0e0; }}
  .meta {{ width: 100%; margin-bottom: 20px; border-collapse: collapse; }}
  .meta td {{ padding: 6px 8px; vertical-align: top; }}
  .label {{ color: #666; font-size: 11px; text-transform: uppercase; }}
  .val {{ font-weight: bold; font-size: 13px; }}
  table.items {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
  table.items th {{ background: #f4f1ea; color: #1c1c1c; padding: 10px 8px; text-align: left; border-bottom: 2px solid #8d6e26; font-size: 12px; }}
  table.items td {{ padding: 9px 8px; border-bottom: 1px solid #e6e6e6; }}
  .center {{ text-align: center; }}
  .right {{ text-align: right; }}
  .total-box {{ margin-top: 18px; text-align: right; font-size: 16px; font-weight: bold; color: #8d6e26; }}
  .footer {{ margin-top: 32px; padding-top: 12px; border-top: 1px solid #ddd; font-size: 11px; color: #777; text-align: center; }}
</style>
</head>
<body>
  <div class="header">
    <h1>ERP UTEC — Comprobante de Compra</h1>
    <p>Folio: {pedido.numero_pedido} &bull; Fecha: {fecha_str}</p>
  </div>
  <table class="meta">
    <tr>
      <td style="width:55%;">
        <div class="label">Cliente</div>
        <div class="val">{pedido.cliente.nombre}</div>
        <div>{getattr(pedido.cliente, 'correo', '')}</div>
      </td>
      <td style="width:45%;">
        <div class="label">Estado del pago</div>
        <div class="val">{pedido.get_estado_display()}</div>
      </td>
    </tr>
  </table>
  <table class="items">
    <thead>
      <tr>
        <th>Producto</th>
        <th class="center">Cant.</th>
        <th class="right">Precio Unit.</th>
        <th class="right">Subtotal</th>
      </tr>
    </thead>
    <tbody>
      {detalle_pdf}
    </tbody>
  </table>
  <div class="total-box">Total Pagado: ${pedido.total_pagado} MXN</div>
  <div class="footer">
    Documento generado electrónicamente por ERP UTEC. Conserva este comprobante para cualquier aclaración.
  </div>
</body>
</html>"""

    try:
        return weasyprint.HTML(string=html_pdf).write_pdf()
    except Exception as exc:
        logger.error(f'[PDF pedido] Error renderizando PDF de {pedido.numero_pedido}: {exc}')
        return None


def enviar_correo_pedido_inmediato(pedido) -> bool:
    """Construye y envía el correo de confirmación de compra con PDF adjunto."""
    destinatario = getattr(pedido.cliente, 'correo', '').strip()
    if not destinatario:
        logger.warning(f'[Correo pedido] Pedido {pedido.numero_pedido} sin correo de cliente.')
        return False

    raw_from = getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@erp-utec.com')
    _, clean_email = parseaddr(raw_from)
    clean_email = clean_email or raw_from
    remitente = formataddr(('ERP UTEC', clean_email))

    asunto = f'Comprobante de pedido {pedido.numero_pedido} - ERP UTEC'

    items = pedido.items_snapshot or []
    lineas_txt = []
    filas_html = []

    for item in items:
        nombre = item.get('nombre', 'Producto')
        cantidad = int(item.get('cantidad', 1))
        precio = item.get('precio', '0.00')
        lineas_txt.append(f'- {nombre} x{cantidad} (${precio} c/u)')
        filas_html.append(
            f'<tr>'
            f'<td style="padding:8px;border-bottom:1px solid #eee;">{nombre}</td>'
            f'<td style="padding:8px;border-bottom:1px solid #eee;text-align:center;">{cantidad}</td>'
            f'<td style="padding:8px;border-bottom:1px solid #eee;text-align:right;">${precio}</td>'
            f'</tr>'
        )

    detalle_txt = '\n'.join(lineas_txt) if lineas_txt else '- Artículos del pedido'
    detalle_html = ''.join(filas_html)

    cuerpo_txt = (
        f'Hola {pedido.cliente.nombre},\n\n'
        f'Gracias por tu compra en ERP UTEC. Tu pago ha sido confirmado y adjuntamos tu comprobante en formato PDF.\n\n'
        f'Número de pedido: {pedido.numero_pedido}\n'
        f'Estado: {pedido.get_estado_display()}\n'
        f'Total pagado: ${pedido.total_pagado} MXN\n\n'
        f'Detalle de tu compra:\n{detalle_txt}\n\n'
        f'Si tienes alguna duda sobre tu pedido, responde directamente a este correo.\n\n'
        f'Atentamente,\nEquipo ERP UTEC'
    )

    cuerpo_html = f"""<!DOCTYPE html>
<html lang="es">
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:20px;background-color:#f4f4f5;font-family:Arial,Helvetica,sans-serif;">
  <div style="max-width:600px;margin:0 auto;background:#ffffff;border:1px solid #e5e5e5;border-radius:8px;overflow:hidden;">
    <div style="background:#1c1c1c;color:#ffffff;padding:20px;text-align:center;">
      <h2 style="margin:0;color:#d4af37;font-size:20px;">Confirmación de Pedido</h2>
      <p style="margin:6px 0 0;font-size:14px;color:#e5e5e5;">Folio: {pedido.numero_pedido}</p>
    </div>
    <div style="padding:24px;color:#333333;line-height:1.5;">
      <p>Hola <strong>{pedido.cliente.nombre}</strong>,</p>
      <p>Hemos confirmado tu pago correctamente. Adjunto a este correo encontrarás tu <strong>comprobante en PDF</strong> listo para descargar.</p>
      <table style="width:100%;border-collapse:collapse;margin:16px 0;font-size:14px;">
        <thead>
          <tr style="background:#f8f9fa;">
            <th style="padding:8px;text-align:left;border-bottom:2px solid #8d6e26;">Producto</th>
            <th style="padding:8px;text-align:center;border-bottom:2px solid #8d6e26;">Cant.</th>
            <th style="padding:8px;text-align:right;border-bottom:2px solid #8d6e26;">Precio</th>
          </tr>
        </thead>
        <tbody>
          {detalle_html}
        </tbody>
      </table>
      <p style="text-align:right;font-size:17px;font-weight:bold;color:#8d6e26;">
        Total pagado: ${pedido.total_pagado} MXN
      </p>
      <hr style="border:none;border-top:1px solid #eeeeee;margin:20px 0;">
      <p style="font-size:12px;color:#6c757d;margin:0;">
        Este mensaje fue enviado por ERP UTEC como comprobante de tu transacción. Si necesitas ayuda, responde directamente a este correo.
      </p>
    </div>
  </div>
</body>
</html>"""

    try:
        msg = EmailMultiAlternatives(
            subject=asunto,
            body=cuerpo_txt,
            from_email=remitente,
            to=[destinatario],
            reply_to=[clean_email],
        )
        msg.attach_alternative(cuerpo_html, 'text/html')

        pdf_bytes = _generar_pdf_pedido(pedido)
        if pdf_bytes:
            nombre_archivo = f'Comprobante_{pedido.numero_pedido}.pdf'
            msg.attach(nombre_archivo, pdf_bytes, 'application/pdf')

        enviados = msg.send(fail_silently=False)
        logger.info(f'[Correo pedido] Enviado ({enviados}) a {destinatario} para {pedido.numero_pedido}.')
        return enviados > 0
    except Exception as exc:
        logger.error(f'[Correo pedido] Error enviando a {destinatario}: {exc}')
        print(f'[MAIL_ERROR] {exc}', flush=True)
        return False


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    name='ventas.enviar_confirmacion_pedido',
)
def enviar_confirmacion_pedido(self, pedido_id: int) -> dict:
    """Envía el correo de confirmación de pedido al cliente."""
    from ventas.models import Pedido

    try:
        pedido = Pedido.objects.select_related('cliente').get(pk=pedido_id)
    except Pedido.DoesNotExist:
        logger.error(f'[Tarea enviar_confirmacion] Pedido {pedido_id} no existe.')
        return {'estado': 'error', 'pedido_id': pedido_id}

    logger.info(
        f'[Tarea enviar_confirmacion] Procesando pedido '
        f'{pedido.numero_pedido} para {pedido.cliente.correo}. '
        f'Total: ${pedido.total_pagado}. '
        f'Timestamp: {timezone.now().isoformat()}'
    )

    enviar_correo_pedido_inmediato(pedido)

    return {
        'estado': 'ok',
        'pedido_id': pedido_id,
        'numero': pedido.numero_pedido,
        'cliente': pedido.cliente.correo,
    }


@shared_task(
    bind=True,
    max_retries=1,
    name='ventas.verificar_stock_bajo',
)
def verificar_stock_bajo(self, umbral: int = 5) -> dict:
    """Verifica productos con stock por debajo del umbral (placeholder W16)."""
    from productos.models import Producto

    productos_bajos = list(
        Producto.objects
        .filter(activo=True, stock__lt=umbral)
        .values('pk', 'nombre', 'stock')
        .order_by('stock')
    )

    if productos_bajos:
        logger.warning(
            f'[Tarea verificar_stock] {len(productos_bajos)} producto(s) '
            f'con stock < {umbral}: '
            f'{[p["nombre"] for p in productos_bajos]}'
        )
    else:
        logger.info(
            f'[Tarea verificar_stock] Todos los productos tienen '
            f'stock >= {umbral}. OK.'
        )

    return {
        'umbral': umbral,
        'productos_bajos': productos_bajos,
        'total': len(productos_bajos),
    }
