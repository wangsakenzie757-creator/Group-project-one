if __name__ == '__main__':
    import django
    import os

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'oasis.settings')
    django.setup()

    from django.core.management import call_command

    call_command("mqtt_listener")