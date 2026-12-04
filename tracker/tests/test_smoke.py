def test_django_boots():
    from django.conf import settings

    assert "core" in settings.INSTALLED_APPS
