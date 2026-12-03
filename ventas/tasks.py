"""Tareas asíncronas de la app ventas — W16."""
import base64
import logging
from decimal import Decimal
from email.mime.image import MIMEImage
from email.utils import formataddr, parseaddr
from pathlib import Path
from types import SimpleNamespace

from celery import shared_task
from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

logger = logging.getLogger(__name__)


def _obtener_logo_bytes_y_mime() -> tuple[bytes | None, str]:
    """Busca el archivo de logo en ConfiguracionERP o en static/img/ y devuelve (bytes, ext)."""
    try:
        from configuracion.models import ConfiguracionERP
        config = ConfiguracionERP.get_instance()
        logo_field = getattr(config, 'logo', None)
        if logo_field and getattr(logo_field, 'name', ''):
            logo_path = Path(logo_field.path)
            if logo_path.exists():
                ext = logo_path.suffix.lstrip('.').lower() or 'png'
                if ext == 'jpg':
                    ext = 'jpeg'
                return logo_path.read_bytes(), ext
    except Exception:
        pass

    for rel_static in (
        'img/logo_dandelion.jpg',
        'img/logo_dandelion.jpeg',
        'img/logo_dandelion.png',
        'img/logo.png',
        'images/logo.png',
        'logo.png',
    ):
        found = finders.find(rel_static)
        if found and Path(found).exists():
            p = Path(found)
            ext = p.suffix.lstrip('.').lower() or 'png'
            if ext == 'jpg':
                ext = 'jpeg'
            return p.read_bytes(), ext

    return None, 'png'


def _generar_pdf_pedido(pedido) -> bytes | None:
    """Genera el comprobante PDF usando exactamente la misma plantilla ventas/factura_pdf.html."""
    try:
        import weasyprint
    except Exception as exc:
        logger.warning(f'[PDF pedido] WeasyPrint no disponible: {exc}')
        return None

    try:
        from configuracion.models import ConfiguracionERP
        config = ConfiguracionERP.get_instance()
    except Exception:
        config = None

    ahora = timezone.localtime(timezone.now())
    fecha_doc = getattr(pedido, 'creado_en', None) or ahora
    if timezone.is_aware(fecha_doc):
        fecha_doc = timezone.localtime(fecha_doc)

    cliente = getattr(pedido, 'cliente', None)
    cliente_nombre = getattr(cliente, 'nombre', '') if cliente else 'Público General'
    cliente_domicilio = (
        getattr(cliente, 'direccion', '')
        or getattr(cliente, 'domicilio', '')
        or ''
    ) if cliente else ''
    cliente_email = (
        getattr(cliente, 'correo', '')
        or getattr(cliente, 'email', '')
    ) if cliente else ''
    cliente_telefono = (
        getattr(cliente, 'telefono', '')
        or getattr(cliente, 'celular', '')
    ) if cliente else ''

    logo_src = ''
    logo_bytes, logo_ext = _obtener_logo_bytes_y_mime()
    if logo_bytes:
        b64 = base64.b64encode(logo_bytes).decode('ascii')
        logo_src = f'data:image/{logo_ext};base64,{b64}'

    items = pedido.items_snapshot or []
    detalles = []
    suma_items = Decimal('0.00')
    for item in items:
        cant = int(item.get('cantidad', 1))
        precio_u = Decimal(str(item.get('precio', '0.00') or '0.00'))
        sub = precio_u * cant
        suma_items += sub
        cat_nombre = item.get('categoria', '')
        prod_obj = SimpleNamespace(
            nombre=item.get('nombre', 'Producto'),
            categoria=SimpleNamespace(nombre=cat_nombre) if cat_nombre else None,
        )
        detalles.append(
            SimpleNamespace(
                cantidad=cant,
                producto=prod_obj,
                precio_unitario=precio_u,
                subtotal=sub,
            )
        )

    filas_vacias = range(max(0, 10 - len(detalles)))

    total_val = Decimal(str(getattr(pedido, 'total_pagado', 0) or suma_items))
    subtotal_val = Decimal(str(getattr(pedido, 'subtotal', suma_items or total_val) or total_val))
    impuesto_val = Decimal(str(getattr(pedido, 'impuesto', total_val - subtotal_val) or Decimal('0.00')))
    if impuesto_val < Decimal('0.00'):
        impuesto_val = Decimal('0.00')

    empresa_nombre = getattr(config, 'nombre_empresa', '') if config else ''
    if not empresa_nombre or empresa_nombre.strip().lower() in ('mi empresa erp', 'mi empresa', 'erp utec'):
        empresa_nombre = 'Dandelion Star'

    empresa_direccion = (getattr(config, 'direccion', '') if config else '') or 'Celaya, Guanajuato, México'
    empresa_telefono = (getattr(config, 'telefono', '') if config else '') or ''
    empresa_web = (
        (getattr(config, 'sitio_web', '') if config else '')
        or (getattr(config, 'web', '') if config else '')
        or 'erp-dandelion-star.onrender.com'
    )

    venta_falsa = SimpleNamespace(
        pk=pedido.pk,
        total=total_val,
    )

    context = {
        'venta': venta_falsa,
        'config': config,
        'hoy': ahora,
        'fecha_doc': fecha_doc,
        'cliente_nombre': cliente_nombre,
        'cliente_domicilio': cliente_domicilio,
        'cliente_email': cliente_email,
        'cliente_telefono': cliente_telefono,
        'logo_src': logo_src,
        'detalles': detalles,
        'filas_vacias': filas_vacias,
        'subtotal': subtotal_val,
        'impuesto': impuesto_val,
        'empresa_nombre': empresa_nombre,
        'empresa_direccion': empresa_direccion,
        'empresa_telefono': empresa_telefono,
        'empresa_web': empresa_web,
        'metodo_pago': 'Tarjeta (Stripe)',
    }

    try:
        html_string = render_to_string('ventas/factura_pdf.html', context)
        base_url = getattr(settings, 'SITE_DOMAIN', 'https://erp-dandelion-star.onrender.com/')
        return weasyprint.HTML(string=html_string, base_url=base_url).write_pdf()
    except Exception as exc:
        logger.error(f'[PDF pedido] Error renderizando factura_pdf.html para {pedido.numero_pedido}: {exc}')
        return None


def notificar_stock_bajo_inmediato(umbral: int = 5, productos_ids: list[int] | None = None) -> list[dict]:
    """Consulta productos con stock < umbral y envía alerta por correo al administrador."""
    from productos.models import Producto

    qs = Producto.objects.filter(activo=True, stock__lt=umbral)
    if productos_ids:
        qs = qs.filter(pk__in=productos_ids)

    productos_bajos = list(qs.values('pk', 'nombre', 'stock').order_by('stock'))
    if not productos_bajos:
        return []

    empresa_nombre = 'Dandelion Star'
    raw_from = getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@erp-dandelion-star.onrender.com')
    _, clean_from = parseaddr(raw_from)
    clean_from = clean_from or raw_from
    remitente = formataddr((empresa_nombre, clean_from))

    raw_admin = getattr(settings, 'ADMIN_EMAIL', clean_from)
    _, clean_admin = parseaddr(raw_admin)
    destinatario = clean_admin or clean_from

    if not destinatario:
        logger.warning('[Stock bajo] No hay ADMIN_EMAIL ni DEFAULT_FROM_EMAIL configurado.')
        return productos_bajos

    asunto = f'Alerta de Inventario: {len(productos_bajos)} producto(s) con stock bajo — {empresa_nombre}'

    lineas_txt = []
    filas_html = []
    for prod in productos_bajos:
        stock_actual = int(prod['stock'])
        etiqueta = 'AGOTADO' if stock_actual <= 0 else 'STOCK BAJO'
        color_badge = '#b91c1c' if stock_actual <= 0 else '#b45309'
        bg_badge = '#fee2e2' if stock_actual <= 0 else '#fef3c7'
        lineas_txt.append(f"- {prod['nombre']}: {stock_actual} unidad(es) [{etiqueta}]")
        filas_html.append(
            f'<tr>'
            f'<td style="padding:10px 8px;border-bottom:1px solid #eeeeee;"><strong>{prod["nombre"]}</strong></td>'
            f'<td style="padding:10px 8px;border-bottom:1px solid #eeeeee;text-align:center;font-weight:bold;">{stock_actual}</td>'
            f'<td style="padding:10px 8px;border-bottom:1px solid #eeeeee;text-align:center;">'
            f'<span style="background:{bg_badge};color:{color_badge};padding:3px 8px;border-radius:12px;font-size:11px;font-weight:bold;">{etiqueta}</span>'
            f'</td>'
            f'</tr>'
        )

    detalle_txt = '\n'.join(lineas_txt)
    detalle_html = ''.join(filas_html)

    logo_bytes, logo_ext = _obtener_logo_bytes_y_mime()
    if logo_bytes:
        logo_html = (
            '<img src="cid:logo_dandelion" alt="Dandelion Star" width="68" height="68" '
            'style="display:block;width:68px;height:68px;border-radius:50%;border:2px solid #B8963E;object-fit:cover;">'
        )
    else:
        logo_html = (
            '<div style="width:68px;height:68px;border-radius:50%;border:2px solid #B8963E;'
            'background:#1e1e1e;color:#E6C775;text-align:center;line-height:68px;'
            'font-family:Georgia,serif;font-size:20px;font-weight:bold;">DS</div>'
        )

    cuerpo_txt = (
        f'Alerta de Inventario — {empresa_nombre}\n\n'
        f'Los siguientes productos tienen existencias por debajo del mínimo ({umbral} unidades):\n\n'
        f'{detalle_txt}\n\n'
        f'Te recomendamos reabastecer el inventario desde el panel de {empresa_nombre}.'
    )

    cuerpo_html = f"""<!DOCTYPE html>
<html lang="es">
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:20px;background-color:#f4f4f5;font-family:Georgia,'Times New Roman',serif;">
  <div style="max-width:600px;margin:0 auto;background:#ffffff;border:1px solid #dcdcdc;border-radius:8px;overflow:hidden;">
    <table style="width:100%;border-collapse:collapse;background:#1A1A1A;color:#ffffff;">
      <tr>
        <td style="width:84px;padding:16px 12px 16px 20px;vertical-align:middle;text-align:left;">
          {logo_html}
        </td>
        <td style="padding:16px 20px 16px 6px;vertical-align:middle;text-align:left;">
          <div style="font-size:22px;font-style:italic;color:#E6C775;letter-spacing:0.5px;">{empresa_nombre}</div>
          <div style="font-family:Arial,sans-serif;font-size:12px;color:#fca5a5;margin-top:4px;font-weight:bold;">
            Alerta de Stock Bajo (Mínimo: {umbral} uds.)
          </div>
        </td>
      </tr>
    </table>

    <div style="padding:24px;color:#222222;font-family:Arial,Helvetica,sans-serif;line-height:1.5;">
      <p style="margin-top:0;">Hola,</p>
      <p>Se detectaron <strong>{len(productos_bajos)} producto(s)</strong> con inventario bajo o agotado en <strong>{empresa_nombre}</strong>:</p>

      <table style="width:100%;border-collapse:collapse;margin:18px 0;font-size:14px;">
        <thead>
          <tr style="background:#232323;color:#ffffff;">
            <th style="padding:9px 8px;text-align:left;font-weight:normal;">PRODUCTO</th>
            <th style="padding:9px 8px;text-align:center;font-weight:normal;">STOCK ACTUAL</th>
            <th style="padding:9px 8px;text-align:center;font-weight:normal;">ESTADO</th>
          </tr>
        </thead>
        <tbody>
          {detalle_html}
        </tbody>
      </table>

      <hr style="border:none;border-top:1px solid #B8963E;margin:20px 0;">
      <p style="font-size:12px;color:#6c757d;margin:0;">
        Notificación automática generada por el sistema de inventario de <strong>{empresa_nombre}</strong>.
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
            reply_to=[clean_from],
        )
        msg.attach_alternative(cuerpo_html, 'text/html')

        if logo_bytes:
            img_inline = MIMEImage(logo_bytes, _subtype=logo_ext)
            img_inline.add_header('Content-ID', '<logo_dandelion>')
            img_inline.add_header('Content-Disposition', 'inline', filename=f'logo_dandelion.{logo_ext}')
            msg.attach(img_inline)

        msg.send(fail_silently=False)
        logger.info(f'[Stock bajo] Alerta enviada a {destinatario} por {len(productos_bajos)} producto(s).')
    except Exception as exc:
        logger.error(f'[Stock bajo] Error enviando alerta a {destinatario}: {exc}')

    return productos_bajos


def enviar_correo_pedido_inmediato(pedido) -> bool:
    """Construye y envía el correo de confirmación con el logo de Dandelion Star y el PDF oficial."""
    destinatario = getattr(pedido.cliente, 'correo', '').strip()
    if not destinatario:
        logger.warning(f'[Correo pedido] Pedido {pedido.numero_pedido} sin correo de cliente.')
        return False

    empresa_nombre = 'Dandelion Star'
    raw_from = getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@erp-dandelion-star.onrender.com')
    _, clean_email = parseaddr(raw_from)
    clean_email = clean_email or raw_from
    remitente = formataddr((empresa_nombre, clean_email))

    asunto = f'Comprobante de compra {pedido.numero_pedido} — {empresa_nombre}'

    items = pedido.items_snapshot or []
    lineas_txt = []
    filas_html = []
    productos_ids_pedido = []

    for item in items:
        nombre = item.get('nombre', 'Producto')
        cantidad = int(item.get('cantidad', 1))
        precio = item.get('precio', '0.00')
        pid = item.get('producto_id') or item.get('id')
        if pid:
            try:
                productos_ids_pedido.append(int(pid))
            except (ValueError, TypeError):
                pass
        lineas_txt.append(f'- {nombre} x{cantidad} (${precio} c/u)')
        filas_html.append(
            f'<tr>'
            f'<td style="padding:10px 8px;border-bottom:1px solid #eeeeee;">{nombre}</td>'
            f'<td style="padding:10px 8px;border-bottom:1px solid #eeeeee;text-align:center;">{cantidad}</td>'
            f'<td style="padding:10px 8px;border-bottom:1px solid #eeeeee;text-align:right;">${precio}</td>'
            f'</tr>'
        )

    detalle_txt = '\n'.join(lineas_txt) if lineas_txt else '- Artículos del pedido'
    detalle_html = ''.join(filas_html)

    logo_bytes, logo_ext = _obtener_logo_bytes_y_mime()
    if logo_bytes:
        logo_html = (
            '<img src="cid:logo_dandelion" alt="Dandelion Star" width="68" height="68" '
            'style="display:block;width:68px;height:68px;border-radius:50%;border:2px solid #B8963E;object-fit:cover;">'
        )
    else:
        logo_html = (
            '<div style="width:68px;height:68px;border-radius:50%;border:2px solid #B8963E;'
            'background:#1e1e1e;color:#E6C775;text-align:center;line-height:68px;'
            'font-family:Georgia,serif;font-size:20px;font-weight:bold;">DS</div>'
        )

    cuerpo_txt = (
        f'Hola {pedido.cliente.nombre},\n\n'
        f'Gracias por tu compra en {empresa_nombre}. Tu pago ha sido confirmado y adjuntamos tu factura/comprobante en formato PDF.\n\n'
        f'Número de pedido: {pedido.numero_pedido}\n'
        f'Estado: {pedido.get_estado_display()}\n'
        f'Total pagado: ${pedido.total_pagado} MXN\n\n'
        f'Detalle de tu compra:\n{detalle_txt}\n\n'
        f'Atentamente,\n{empresa_nombre}'
    )

    cuerpo_html = f"""<!DOCTYPE html>
<html lang="es">
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:20px;background-color:#f4f4f5;font-family:Georgia,'Times New Roman',serif;">
  <div style="max-width:600px;margin:0 auto;background:#ffffff;border:1px solid #dcdcdc;border-radius:8px;overflow:hidden;">
    <table style="width:100%;border-collapse:collapse;background:#1A1A1A;color:#ffffff;">
      <tr>
        <td style="width:84px;padding:16px 12px 16px 20px;vertical-align:middle;text-align:left;">
          {logo_html}
        </td>
        <td style="padding:16px 20px 16px 6px;vertical-align:middle;text-align:left;">
          <div style="font-size:22px;font-style:italic;color:#E6C775;letter-spacing:0.5px;">{empresa_nombre}</div>
          <div style="font-family:Arial,sans-serif;font-size:12px;color:#cccccc;margin-top:4px;">
            Comprobante de Compra &bull; Folio {pedido.numero_pedido}
          </div>
        </td>
      </tr>
    </table>

    <div style="padding:24px;color:#222222;font-family:Arial,Helvetica,sans-serif;line-height:1.5;">
      <p style="margin-top:0;">Hola <strong>{pedido.cliente.nombre}</strong>,</p>
      <p>Hemos confirmado tu pago correctamente. Adjunto a este correo encontrarás tu <strong>factura oficial en PDF</strong> lista para descargar.</p>

      <table style="width:100%;border-collapse:collapse;margin:18px 0;font-size:14px;">
        <thead>
          <tr style="background:#232323;color:#ffffff;">
            <th style="padding:9px 8px;text-align:left;font-weight:normal;letter-spacing:0.5px;">PRODUCTO</th>
            <th style="padding:9px 8px;text-align:center;font-weight:normal;letter-spacing:0.5px;">CANT.</th>
            <th style="padding:9px 8px;text-align:right;font-weight:normal;letter-spacing:0.5px;">PRECIO</th>
          </tr>
        </thead>
        <tbody>
          {detalle_html}
        </tbody>
      </table>

      <p style="text-align:right;font-size:17px;font-weight:bold;color:#8d6e26;margin:16px 0;">
        Total pagado: ${pedido.total_pagado} MXN
      </p>

      <hr style="border:none;border-top:1px solid #B8963E;margin:20px 0;">
      <p style="font-size:12px;color:#6c757d;margin:0;">
        Enviado por <strong>{empresa_nombre}</strong>. Conserva el PDF adjunto como comprobante oficial de tu compra.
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

        if logo_bytes:
            img_inline = MIMEImage(logo_bytes, _subtype=logo_ext)
            img_inline.add_header('Content-ID', '<logo_dandelion>')
            img_inline.add_header('Content-Disposition', 'inline', filename=f'logo_dandelion.{logo_ext}')
            msg.attach(img_inline)

        pdf_bytes = _generar_pdf_pedido(pedido)
        if pdf_bytes:
            nombre_archivo = f'factura_{pedido.pk:05d}.pdf'
            msg.attach(nombre_archivo, pdf_bytes, 'application/pdf')

        enviados = msg.send(fail_silently=False)
        logger.info(f'[Correo pedido] Enviado ({enviados}) a {destinatario} para {pedido.numero_pedido}.')

        # Verificar si alguno de los productos comprados quedó con stock bajo
        try:
            notificar_stock_bajo_inmediato(umbral=5, productos_ids=productos_ids_pedido or None)
        except Exception as stock_exc:
            logger.warning(f'[Stock bajo] Error verificando stock tras pedido {pedido.numero_pedido}: {stock_exc}')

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
    """Verifica productos con stock por debajo del umbral y notifica por correo."""
    productos_bajos = notificar_stock_bajo_inmediato(umbral=umbral)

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

def enviar_reporte_diario_inmediato(fecha_objetivo=None) -> dict:
    """Genera y envia por correo el resumen diario de ventas, pedidos e inventario."""
    from productos.models import Producto
    from ventas.models import Pedido, Venta

    ahora = timezone.localtime(timezone.now())
    dia = fecha_objetivo or ahora.date()

    ventas_qs = Venta.objects.filter(fecha__date=dia)
    pedidos_qs = Pedido.objects.filter(fecha_pedido__date=dia).exclude(estado__iexact='cancelado')

    total_ventas_internas = Decimal('0.00')
    for v in ventas_qs:
        try:
            total_ventas_internas += Decimal(str(v.total or 0))
        except Exception:
            pass

    total_pedidos_web = sum((Decimal(str(p.total_pagado or 0)) for p in pedidos_qs), Decimal('0.00'))
    gran_total = total_ventas_internas + total_pedidos_web

    num_ventas = ventas_qs.count()
    num_pedidos = pedidos_qs.count()

    productos_bajos = list(
        Producto.objects.filter(activo=True, stock__lt=5)
        .values('nombre', 'stock')
        .order_by('stock')
    )

    empresa_nombre = 'Dandelion Star'
    raw_from = getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@erp-dandelion-star.onrender.com')
    _, clean_from = parseaddr(raw_from)
    clean_from = clean_from or raw_from
    remitente = formataddr((empresa_nombre, clean_from))

    raw_admin = getattr(settings, 'ADMIN_EMAIL', clean_from)
    _, clean_admin = parseaddr(raw_admin)
    destinatario = clean_admin or clean_from

    fecha_str = dia.strftime('%d/%m/%Y')
    asunto = f'Reporte Diario ({fecha_str}) - {empresa_nombre}'

    logo_bytes, logo_ext = _obtener_logo_bytes_y_mime()
    if logo_bytes:
        logo_html = (
            '<img src="cid:logo_dandelion" alt="Dandelion Star" width="68" height="68" '
            'style="display:block;width:68px;height:68px;border-radius:50%;border:2px solid #B8963E;object-fit:cover;">'
        )
    else:
        logo_html = (
            '<div style="width:68px;height:68px;border-radius:50%;border:2px solid #B8963E;'
            'background:#1e1e1e;color:#E6C775;text-align:center;line-height:68px;'
            'font-family:Georgia,serif;font-size:20px;font-weight:bold;">DS</div>'
        )

    if productos_bajos:
        filas_stock = ''.join(
            f'<tr>'
            f'<td style="padding:8px;border-bottom:1px solid #eeeeee;">{p["nombre"]}</td>'
            f'<td style="padding:8px;border-bottom:1px solid #eeeeee;text-align:center;font-weight:bold;color:#b91c1c;">{p["stock"]} uds.</td>'
            f'</tr>'
            for p in productos_bajos
        )
        bloque_stock_html = f"""
        <h3 style="font-size:15px;color:#232323;margin:22px 0 8px 0;">Productos con Stock Bajo (&lt; 5 uds.)</h3>
        <table style="width:100%;border-collapse:collapse;font-size:13px;">
          <thead>
            <tr style="background:#232323;color:#ffffff;">
              <th style="padding:8px;text-align:left;font-weight:normal;">PRODUCTO</th>
              <th style="padding:8px;text-align:center;font-weight:normal;">STOCK</th>
            </tr>
          </thead>
          <tbody>{filas_stock}</tbody>
        </table>"""
        bloque_stock_txt = '\n'.join(f"- {p['nombre']}: {p['stock']} uds." for p in productos_bajos)
    else:
        bloque_stock_html = '<p style="font-size:13px;color:#15803d;margin-top:18px;">&#10003; Todo el inventario se encuentra en niveles optimos (&ge; 5 unidades).</p>'
        bloque_stock_txt = 'Todo el inventario se encuentra en niveles optimos (>= 5 unidades).'

    cuerpo_txt = (
        f'Reporte Diario de Operaciones - {empresa_nombre} ({fecha_str})\n\n'
        f'Ventas internas ({num_ventas}): ${total_ventas_internas:.2f} MXN\n'
        f'Pedidos en tienda ({num_pedidos}): ${total_pedidos_web:.2f} MXN\n'
        f'Ingreso total del dia: ${gran_total:.2f} MXN\n\n'
        f'Estado de Inventario:\n{bloque_stock_txt}\n'
    )

    cuerpo_html = f"""<!DOCTYPE html>
<html lang="es">
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:20px;background-color:#f4f4f5;font-family:Georgia,'Times New Roman',serif;">
  <div style="max-width:600px;margin:0 auto;background:#ffffff;border:1px solid #dcdcdc;border-radius:8px;overflow:hidden;">
    <table style="width:100%;border-collapse:collapse;background:#1A1A1A;color:#ffffff;">
      <tr>
        <td style="width:84px;padding:16px 12px 16px 20px;vertical-align:middle;text-align:left;">
          {logo_html}
        </td>
        <td style="padding:16px 20px 16px 6px;vertical-align:middle;text-align:left;">
          <div style="font-size:22px;font-style:italic;color:#E6C775;letter-spacing:0.5px;">{empresa_nombre}</div>
          <div style="font-family:Arial,sans-serif;font-size:12px;color:#cccccc;margin-top:4px;">
            Reporte Diario de Operaciones &bull; {fecha_str}
          </div>
        </td>
      </tr>
    </table>

    <div style="padding:24px;color:#222222;font-family:Arial,Helvetica,sans-serif;line-height:1.5;">
      <p style="margin-top:0;">Resumen de actividad correspondiente al <strong>{fecha_str}</strong>:</p>

      <table style="width:100%;border-collapse:collapse;margin:16px 0;font-size:14px;">
        <thead>
          <tr style="background:#232323;color:#ffffff;">
            <th style="padding:9px 8px;text-align:left;font-weight:normal;">CANAL</th>
            <th style="padding:9px 8px;text-align:center;font-weight:normal;">OPERACIONES</th>
            <th style="padding:9px 8px;text-align:right;font-weight:normal;">TOTAL</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td style="padding:10px 8px;border-bottom:1px solid #eeeeee;">Ventas en Mostrador / ERP</td>
            <td style="padding:10px 8px;border-bottom:1px solid #eeeeee;text-align:center;">{num_ventas}</td>
            <td style="padding:10px 8px;border-bottom:1px solid #eeeeee;text-align:right;">${total_ventas_internas:.2f}</td>
          </tr>
          <tr>
            <td style="padding:10px 8px;border-bottom:1px solid #eeeeee;">Pedidos Tienda Online</td>
            <td style="padding:10px 8px;border-bottom:1px solid #eeeeee;text-align:center;">{num_pedidos}</td>
            <td style="padding:10px 8px;border-bottom:1px solid #eeeeee;text-align:right;">${total_pedidos_web:.2f}</td>
          </tr>
          <tr style="background:#faf8f2;font-weight:bold;">
            <td style="padding:11px 8px;color:#8d6e26;">INGRESO TOTAL DEL DIA</td>
            <td style="padding:11px 8px;text-align:center;color:#8d6e26;">{num_ventas + num_pedidos}</td>
            <td style="padding:11px 8px;text-align:right;color:#8d6e26;font-size:16px;">${gran_total:.2f} MXN</td>
          </tr>
        </tbody>
      </table>

      {bloque_stock_html}

      <hr style="border:none;border-top:1px solid #B8963E;margin:20px 0;">
      <p style="font-size:12px;color:#6c757d;margin:0;">
        Reporte generado automaticamente por el ERP de <strong>{empresa_nombre}</strong>.
      </p>
    </div>
  </div>
</body>
</html>"""

    enviado = False
    error_envio = None
    if destinatario:
        try:
            msg = EmailMultiAlternatives(
                subject=asunto,
                body=cuerpo_txt,
                from_email=remitente,
                to=[destinatario],
                reply_to=[clean_from],
            )
            msg.attach_alternative(cuerpo_html, 'text/html')
            if logo_bytes:
                img_inline = MIMEImage(logo_bytes, _subtype=logo_ext)
                img_inline.add_header('Content-ID', '<logo_dandelion>')
                img_inline.add_header('Content-Disposition', 'inline', filename=f'logo_dandelion.{logo_ext}')
                msg.attach(img_inline)
            msg.send(fail_silently=False)
            enviado = True
            logger.info(f'[Reporte diario] Enviado a {destinatario} ({fecha_str}).')
        except Exception as exc:
            error_envio = str(exc)
            logger.error(f'[Reporte diario] Error enviando a {destinatario}: {exc}')

    return {
        'fecha': fecha_str,
        'ventas': num_ventas,
        'pedidos': num_pedidos,
        'total': str(gran_total),
        'enviado': enviado,
        'error_envio': error_envio,
    }


@shared_task(
    bind=True,
    max_retries=2,
    default_retry_delay=300,
    name='ventas.enviar_reporte_diario',
)
def enviar_reporte_diario(self) -> dict:
    """Tarea programada de Celery Beat para enviar el reporte diario."""
    return enviar_reporte_diario_inmediato()
