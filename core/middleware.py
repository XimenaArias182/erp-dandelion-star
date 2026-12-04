import threading
from django.core.cache import cache
from django.utils import timezone


class AutoReporteDiarioMiddleware:
    """Dispara una única vez al día el reporte diario de operaciones a partir de las 18:00."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            ahora = timezone.localtime(timezone.now())
            if (ahora.hour, ahora.minute) >= (18, 0):
                clave = f'reporte_diario_enviado_{ahora.date().isoformat()}'
                if cache.add(clave, True, timeout=86400):
                    from ventas.tasks import enviar_reporte_diario_inmediato
                    threading.Thread(target=enviar_reporte_diario_inmediato, daemon=True).start()
        except Exception:
            pass
        return self.get_response(request)
