import os
import dj_database_url
# core/settings.py
import environ
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

# ── Variables de entorno ──────────────────────────────────────────────────
env = environ.Env(DEBUG=(bool, True))
environ.Env.read_env(BASE_DIR / '.env', encoding='utf-8')

SECRET_KEY = env('SECRET_KEY', default='dev-key-insegura-solo-para-desarrollo')
DEBUG = env('DEBUG', default=True)
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['.onrender.com', 'localhost', '127.0.0.1'])

INSTALLED_APPS = [
    'jazzmin',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sites',
    # Terceros
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'rest_framework',
    'django_filters',
    'rest_framework.authtoken', 
    'whitenoise.runserver_nostatic',
    # Apps del ERP
    'core',
    'clientes',
    'proveedores',
    'productos',
    'ventas',
    'catalogo',
    'reportes',
    'configuracion',
]

MIDDLEWARE = [
    'core.middleware.AutoReporteDiarioMiddleware',
    "productos.variantes_hooks.ProductoVariantesMiddleware",
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'allauth.account.middleware.AccountMiddleware',
]

ROOT_URLCONF = 'core.urls'

# ── Templates ─────────────────────────────────────────────────────────────
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'configuracion.context_processors.config_erp',
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'catalogo.context_processors.carrito_info',
            ],
        },
    },
]

# ── Base de datos ─────────────────────────────────────────────────────────
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# ── Internacionalización ──────────────────────────────────────────────────
LANGUAGE_CODE = 'es-mx'
TIME_ZONE     = 'America/Mexico_City'
USE_I18N      = True
USE_TZ        = True

# ── Archivos estáticos ────────────────────────────────────────────────────
STATIC_URL  = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
WHITENOISE_MANIFEST_STRICT = False
STATICFILES_DIRS = [BASE_DIR / 'static']

# ── Archivos media ────────────────────────────────────────────────────────
MEDIA_URL  = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# ── Autenticación ─────────────────────────────────────────────────────────
LOGIN_URL           = '/accounts/login/'
LOGIN_REDIRECT_URL  = '/productos/'
LOGOUT_REDIRECT_URL = '/'

# ── DRF ──────────────────────────────────────────────────────────────────
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
        'rest_framework.authentication.TokenAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ── DJANGO SITES ──────────────────────────────────────────────────────────
SITE_ID = 1

# ── AUTHENTICATION BACKENDS ───────────────────────────────────────────────
AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'allauth.account.auth_backends.AuthenticationBackend',
]

# ── ALLAUTH ───────────────────────────────────────────────────────────────
ACCOUNT_LOGIN_METHODS      = {'username'}
ACCOUNT_EMAIL_REQUIRED     = False
ACCOUNT_EMAIL_VERIFICATION = 'none'
ACCOUNT_LOGOUT_ON_GET      = True
ACCOUNT_SESSION_REMEMBER   = True

# ── JAZZMIN ───────────────────────────────────────────────────────────────

    

JAZZMIN_SETTINGS = {
    "custom_css": ["css/ds_admin_login.css", "erp_custom.css"],
    "custom_js": "js/ds_global_theme_font.js",
    'site_title':       'Dandelion Star',
    'site_header':      'Ximena Arias Moya',
    'site_brand':       'DANDELION STAR',
    'welcome_sign':     'Bienvenido a Dandelion Star ',
    'copyright':        'Ximena Arias Moya',
    "welcome_sign": "Dandelion Star",
    'site_icon':        'img/logo.png',
    'site_logo':        'img/logo.png',
    'login_logo':       'img/logo.png',
    'search_model':     ['clientes.Cliente', 'productos.Producto'],
    'topmenu_links': [
        {'name': 'Inicio ERP',   'url': '/', 'new_window': False},
        {'name': 'Productos',    'url': '/productos/'},
        {'name': 'Clientes',     'url': '/clientes/'},
        {'name': 'Ventas',       'url': '/ventas/'},
    ],
    'usermenu_links': [
        {'name': 'Ver ERP', 'url': '/', 'new_window': False},
    ],
    'order_with_respect_to': [
        'clientes', 'proveedores', 'productos',
        'ventas', 'configuracion', 'auth',
    ],
    'icons': {
        'auth':                          'fas fa-users-cog',
        'auth.user':                     'fas fa-user',
        'auth.Group':                    'fas fa-users',
        'clientes.Cliente':              'fas fa-user-tie',
        'proveedores.Proveedor':          'fas fa-truck',
        'productos.Categoria':           'fas fa-tags',
        'productos.Producto':            'fas fa-box',
        'ventas.Venta':                  'fas fa-file-invoice-dollar',
        'ventas.DetalleVenta':           'fas fa-list',
        'ventas.Pedido':                 'fas fa-shopping-cart',
        'configuracion.ConfiguracionERP': 'fas fa-cogs',
    },
    'default_icon_parents': 'fas fa-folder',
    'default_icon_children': 'fas fa-circle',
    'related_modal_active':    True,
    'custom_css':              "css/ds_global_theme_font.css",
    'show_sidebar':            True,
    'navigation_expanded':      True,
    'hide_apps':               [],
    'hide_models':             [],
    'changeform_format':       'horizontal_tabs',
    'language_chooser':        False,
}

# En core/settings.py dentro de JAZZMIN_UI_TWEAKS

JAZZMIN_UI_TWEAKS = {
    'navbar_small_text':        False,
    'footer_small_text':        False,
    'body_small_text':          False,
    'brand_small_text':         False,
    'brand_colour':             'navbar-dark',
    'accent':                   'accent-warning',
    'navbar':                   'navbar-dark',
    'no_navbar_border':         False,
    'navbar_fixed':             True,
    'layout_boxed':             False,
    'footer_fixed':             False,
    'sidebar_fixed':            True,
    'sidebar':                  'sidebar-dark-warning',
    'sidebar_nav_small_text':   False,
    'sidebar_disable_expand':   False,
    'sidebar_nav_child_indent': True,
    'sidebar_nav_compact_style': False,
    'sidebar_nav_legacy_style': False,
    'sidebar_nav_flat_style':   False,
    'theme':                    'default',
    'default_theme_mode':       'auto',  # <── Cambiado para eliminar la advertencia
    'button_classes': {
        'primary':   'btn-primary',
        'secondary': 'btn-secondary',
        'info':      'btn-info',
        'warning':   'btn-warning',
        'danger':    'btn-danger',
        'success':   'btn-success',
    },
}

# ── Configuración de Producción (Render) ───────────────────────────────────
if 'RENDER' in os.environ:
    DEBUG = False
    SECRET_KEY = os.environ.get('SECRET_KEY', SECRET_KEY)

RENDER_HOST = os.environ.get('RENDER_EXTERNAL_HOSTNAME')
if RENDER_HOST:
    ALLOWED_HOSTS = [RENDER_HOST, '.onrender.com', 'localhost', '127.0.0.1']
    CSRF_TRUSTED_ORIGINS = [f'https://{RENDER_HOST}', 'https://*.onrender.com']
else:
    ALLOWED_HOSTS = ['*']

if 'DATABASE_URL' in os.environ:
    DATABASES['default'] = dj_database_url.config(
        conn_max_age=600,
        conn_health_checks=True,
    )


# ── STRIPE (Pasarela de pago — W14/W15) ────────────────────────────────────
import os as _os
STRIPE_SECRET_KEY = _os.environ.get('STRIPE_SECRET_KEY', 'sk_test_placeholder')
STRIPE_PUBLISHABLE_KEY = _os.environ.get('STRIPE_PUBLISHABLE_KEY', 'pk_test_placeholder')
STRIPE_WEBHOOK_SECRET = _os.environ.get('STRIPE_WEBHOOK_SECRET', 'whsec_placeholder')


# ── CELERY — Cola de tareas asíncronas (W16) ───────────────────────────────
import os as _os_celery
CELERY_BROKER_URL = _os_celery.environ.get('REDIS_URL', 'redis://localhost:6379/0')
CELERY_RESULT_BACKEND = _os_celery.environ.get('REDIS_URL', 'redis://localhost:6379/0')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TASK_SOFT_TIME_LIMIT = 300
CELERY_TASK_TIME_LIMIT = 360
CELERY_TASK_DEFAULT_QUEUE = 'erp_django'
CELERY_TASK_ALWAYS_EAGER = False
CELERY_TASK_EAGER_PROPAGATES = True


#ALMACENAMIENTO PERMANENTE DE IM?GENES EN CLOUDINARY 
import os as _os_cld
from urllib.parse import urlparse as _urlparse_cld

_cloudinary_url = _os_cld.environ.get('CLOUDINARY_URL', '').strip()
if _cloudinary_url:
    _parsed_cld = _urlparse_cld(_cloudinary_url)
    for _app in ('cloudinary_storage', 'cloudinary'):
        if _app not in INSTALLED_APPS:
            INSTALLED_APPS.append(_app)
    CLOUDINARY_STORAGE = {
        'CLOUD_NAME': _parsed_cld.hostname or '',
        'API_KEY': _parsed_cld.username or '',
        'API_SECRET': _parsed_cld.password or '',
    }
    DEFAULT_FILE_STORAGE = 'cloudinary_storage.storage.MediaCloudinaryStorage'


#GARANTIZAR SIN DUPLICADOS Y STORAGE CLOUDINARY ACTIVO
import os as _os_fix
INSTALLED_APPS = list(dict.fromkeys(INSTALLED_APPS))
if _os_fix.environ.get('CLOUDINARY_URL', '').strip():
    DEFAULT_FILE_STORAGE = 'cloudinary_storage.storage.MediaCloudinaryStorage'
    if 'STORAGES' in globals():
        STORAGES['default'] = {'BACKEND': 'cloudinary_storage.storage.MediaCloudinaryStorage'}


#PARSEAR CREDENCIALES PARA DJANGO-CLOUDINARY-STORAGE 
import os as _os_c
from urllib.parse import urlparse as _urlparse_c

_raw_cloudinary_url = _os_c.environ.get('CLOUDINARY_URL', '').strip()
if _raw_cloudinary_url.startswith('cloudinary://'):
    _u = _urlparse_c(_raw_cloudinary_url)
    CLOUDINARY_STORAGE = {
        'CLOUD_NAME': _u.hostname or '',
        'API_KEY': _u.username or '',
        'API_SECRET': _u.password or '',
    }
    DEFAULT_FILE_STORAGE = 'cloudinary_storage.storage.MediaCloudinaryStorage'
    if 'STORAGES' in globals():
        STORAGES['default'] = {'BACKEND': 'cloudinary_storage.storage.MediaCloudinaryStorage'}


#CONFIGURACION DE CORREO TRANSACCIONAL (SENDGRID SMTP) ???????????????
import os as _os_mail

_sendgrid_key = _os_mail.environ.get('SENDGRID_API_KEY', '').strip()
DEFAULT_FROM_EMAIL = _os_mail.environ.get('DEFAULT_FROM_EMAIL', 'noreply@example.com').strip()
SERVER_EMAIL = DEFAULT_FROM_EMAIL
ADMIN_EMAIL = _os_mail.environ.get('ADMIN_EMAIL', DEFAULT_FROM_EMAIL).strip()

if _sendgrid_key:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = 'smtp.sendgrid.net'
    EMAIL_PORT = 587
    EMAIL_USE_TLS = True
    EMAIL_HOST_USER = 'apikey'
    EMAIL_HOST_PASSWORD = _sendgrid_key
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'


#ENVIO DE CORREOS POR API HTTP DE SENDGRID (PUERTO 443) 
import os as _os_sg_api
if _os_sg_api.environ.get('SENDGRID_API_KEY', '').strip():
    EMAIL_BACKEND = 'core.sendgrid_backend.SendGridAPIBackend'
