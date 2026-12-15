"""Mark unfinished games older than 30 minutes as expired (docs §3, §11, §12).

Run every 15 minutes by the App Platform scheduled job. Finished games are left
alone (they just can no longer be submitted once stale).
"""

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.quiz import constants as C
from apps.quiz.models import Game, GameStatus


class Command(BaseCommand):
    help = "30 dakikadan eski, bitmemiş oyunları 'expired' yapar."

    def handle(self, *args, **options):
        cutoff = timezone.now() - C.GAME_TTL
        count = Game.objects.filter(
            status__in=[GameStatus.STARTED, GameStatus.IN_PROGRESS],
            started_at__lt=cutoff,
        ).update(status=GameStatus.EXPIRED)
        self.stdout.write(f"{count} oyun süresi doldu olarak işaretlendi.")
