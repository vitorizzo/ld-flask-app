from celery.schedules import crontab
import os
from tools.log_utils import get_logger

logger = get_logger('celeryconfig')

broker_url = os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/0')
result_backend = os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')
broker_connection_retry_on_startup = True
task_routes = ('tools.celery_contexts.task_route',)
worker_prefetch_multiplier = 1

logger.info(f"Configurazione Celery: broker_url={broker_url}, result_backend={result_backend}")

DEFAULT_BEAT_SCHEDULE = {
    "payment-links-status": {
        "task": "config.tasks.sync_payment_links_task",
        "schedule": crontab(minute="*/5"),
        "options": {"expires": 240},
    },
    'activity-results-every-minute': {
        'task': 'config.tasks.dispatch_activity_results_task',
        'schedule': crontab(minute='*'),
        'options': {'expires': 55},
    },
    'dispatch-due-mailing-schedules-every-minute': {
        'task': 'config.tasks.dispatch_due_mailing_schedules_task',
        'schedule': crontab(minute='*'),
    },
    'import-articoli': {
        'task': 'config.tasks.import_articoli_task',
        # Ogni 5 minuti, sfalsato di due minuti rispetto alle giacenze.
        # Gli import MatrixWS restano sospesi dalle 23:00 alle 05:59,
        # durante la finestra di manutenzione dei server.
        'schedule': crontab(
            minute='2,7,12,17,22,27,32,37,42,47,52,57',
            hour='6-22',
        ),
        'options': {'expires': 4 * 60},
    },
    'import-giacenze': {
        'task': 'config.tasks.import_giacenze_task',
        'schedule': crontab(minute='*/5', hour='6-22'),
        'options': {'expires': 4 * 60},
    },
    'import-barcode': {
        'task': 'config.tasks.import_barcode_task',
        'schedule': crontab(hour='6', minute='20'),
    },
    'import-anagrafiche': {
        'task': 'config.tasks.import_anagrafiche_task',
        'schedule': crontab(minute='0,30', hour='6-22'),
        'options': {'expires': 25 * 60},
    },
    'import-customer-account-statements-half-hourly': {
        'task': 'config.tasks.import_estratti_conto_clienti_task',
        'schedule': crontab(minute='0,30'),
        'options': {'expires': 25 * 60},
    },
    'poleepo-import-orders': {
        'task': 'config.tasks.import_poleepo_orders_task',
        'schedule': crontab(minute='*/15'),
        'args': ({'background': True},),
    },
    'poleepo-sync-shipments': {
        'task': 'config.tasks.sync_poleepo_shipments_task',
        'schedule': crontab(minute='*/20'),
        'args': ({'limit': 150},),
    },
    'shipping-refresh-open': {
        'task': 'config.tasks.refresh_open_shipments_task',
        'schedule': crontab(minute='*/30'),
        'args': ({'limit': 100},),
    },
    'customer-route-order-reminders': {
        'task': 'config.tasks.dispatch_customer_route_order_reminders_task',
        # Controllo frequente e idempotente: l'orario effettivo e' configurabile.
        'schedule': crontab(minute='*/15'),
        'options': {'expires': 14 * 60},
    },
    'events-social-weekly': {
        'task': 'config.tasks.create_weekly_events_social_post_task',
        'schedule': crontab(hour='9', minute='0', day_of_week='monday'),
    },
    'events-social-weekend': {
        'task': 'config.tasks.create_weekend_events_social_post_task',
        'schedule': crontab(hour='9', minute='0', day_of_week='friday'),
    },
    'support-mailbox-sync': {
        'task': 'config.tasks.sync_support_mailbox_task',
        'schedule': crontab(minute='*/2'),
        'args': (100,),
    },
}

from tools.import_pause import task_paused

beat_schedule = {
    name: entry for name, entry in DEFAULT_BEAT_SCHEDULE.items()
    if not task_paused(entry['task'])
}

timezone = 'Europe/Rome'
beat_scheduler = 'tools.celery_scheduler.PreferenceScheduler'
beat_max_loop_interval = 5
logger.info("Scheduler Celery (beat) configurato con task giornalieri e sync spedizioni/Poleepo periodici.")
