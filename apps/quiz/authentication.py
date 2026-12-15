"""``Authorization: Game <play_token>`` (docs §7).

No cookies or CSRF, so web and mobile clients call the API the same way. The
token is only extracted here; the game service checks it against the stored
hash and answers 404 for a wrong token, so game ids cannot be probed.
"""

from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.permissions import BasePermission

KEYWORD = "Game"


class GameTokenAuthentication(BaseAuthentication):
    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        if not parts or parts[0].decode(errors="replace").lower() != KEYWORD.lower():
            return None
        if len(parts) != 2:
            raise exceptions.AuthenticationFailed("Geçersiz Authorization başlığı.")
        try:
            token = parts[1].decode()
        except UnicodeDecodeError:
            raise exceptions.AuthenticationFailed("Geçersiz oyun anahtarı.") from None
        return (None, token)

    def authenticate_header(self, request) -> str:
        return KEYWORD


class HasGameToken(BasePermission):
    def has_permission(self, request, view) -> bool:
        if not request.auth:
            raise exceptions.NotAuthenticated(
                "Oyun anahtarı gerekli (Authorization: Game <token>)."
            )
        return True


class GameTokenScheme(OpenApiAuthenticationExtension):
    target_class = GameTokenAuthentication
    name = "GameToken"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "header",
            "name": "Authorization",
            "description": "`Game <play_token>`; play_token, POST /games/ yanıtında döner.",
        }
