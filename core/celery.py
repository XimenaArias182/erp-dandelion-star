"""Configuración de la aplicación Celery para el proyecto ERP Django — W16."""
import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

app = Celery('core')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.conf.timezone = 'America/Mexico_City'
app.conf.enable_utc = False
app.autodiscover_tasks()

app.conf.beat_schedule = {
    'reporte-diario-ventas-inventario': {
        'task': 'ventas.enviar_reporte_diario',
        'schedule': crontab(hour=18, minute=0),
        'options': {'expires': 1800},
    },
}


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Tarea de diagnóstico."""
    print(f'Request: {self.request!r}')
