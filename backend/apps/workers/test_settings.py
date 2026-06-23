from config.settings import *  # noqa: F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

MIGRATION_MODULES = {
    'fields': None,
    'knowledge': None,
    'logs': None,
    'prediction': None,
    'recognition': None,
    'tasks': None,
    'users': None,
    'workers': None,
}
