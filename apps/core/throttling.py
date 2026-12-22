"""Per-client rate limits behind a hosting platform's proxy."""

from django.conf import settings
from rest_framework.throttling import ScopedRateThrottle


class ClientIPScopedRateThrottle(ScopedRateThrottle):
    """Identify clients by the header in ``CLIENT_IP_HEADER`` when it is set.

    App Platform puts the client in ``DO-Connecting-IP``; its ``X-Forwarded-For``
    names the ingress server, which would give all players one shared limit.
    """

    def get_ident(self, request) -> str:
        header = settings.CLIENT_IP_HEADER
        client_ip = request.META.get(header, "").strip() if header else ""
        return client_ip or super().get_ident(request)
