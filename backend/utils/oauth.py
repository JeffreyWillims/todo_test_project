import time  # <--- ТЫ ЗАБЫЛ ЭТОТ ИМПОРТ

from django.core.cache import cache
from oauth2_provider.oauth2_validators import OAuth2Validator


class CustomOAuth2Validator(OAuth2Validator):
    def validate_bearer_token(self, token, scopes_required, request):
        # Cache key: token + scopes hash
        # Используем hash, чтобы уникально идентифицировать набор прав
        cache_key = f"oauth_token:{token}:{hash(tuple(scopes_required))}"
        cached = cache.get(cache_key)

        if cached is not None:
            return cached

        # Если в кэше нет, проверяем базу
        valid = super().validate_bearer_token(token, scopes_required, request)

        if valid:
            # Вычисляем TTL (время жизни), чтобы кэш умер вместе с токеном
            # Важно: self.access_token_expiry может быть datetime или timestamp,
            # проверь реализацию в библиотеке, обычно нужен доступ к объекту токена.
            # Для простоты можно ставить фиксированный таймаут, например 60 сек,
            # чтобы не пропустить отзыв токена.
            cache.set(cache_key, valid, timeout=60)
        return valid

    def introspect_token(self, token, token_type_hint, request, *args, **kwargs):
        cache_key = f"oauth_introspect:{token}"
        cached = cache.get(cache_key)
        if cached:
            return cached

        response = super().introspect_token(
            token, token_type_hint, request, *args, **kwargs
        )

        if response.get("active"):
            # Безопасный расчет времени
            exp = response.get("exp", time.time() + 3600)
            timeout = max(0, exp - time.time())
            cache.set(cache_key, response, timeout=timeout)

        return response
