"""Check the question pool in the database (docs §2, §12 checklist).

Every active category must have exactly 40 active questions, each with exactly
4 choices and exactly 1 correct choice. The difficulty mix (14/16/10) and
leftover placeholder questions are reported as warnings. Exits with status 1
when there is any error, so it can gate a deployment.
"""

from collections import Counter

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count, Prefetch, Q

from apps.quiz import constants as C
from apps.quiz.management.commands.seed_questions import PLACEHOLDER_PREFIX
from apps.quiz.models import Category, Question
from apps.quiz.question_bank import difficulty_mix_warning


class Command(BaseCommand):
    help = "Her aktif kategoride tam 40 geçerli aktif soru olduğunu denetler."

    def add_arguments(self, parser):
        parser.add_argument(
            "--strict",
            action="store_true",
            help="Uyarıları da hata say (zorluk dağılımı, yer tutucu sorular).",
        )

    def handle(self, *args, strict: bool, **options):
        errors: list[str] = []
        warnings: list[str] = []

        active_questions = Question.objects.filter(is_active=True).annotate(
            choice_count=Count("choices"),
            correct_count=Count("choices", filter=Q(choices__is_correct=True)),
        )
        categories = Category.objects.prefetch_related(
            Prefetch("questions", queryset=active_questions, to_attr="active_questions")
        )

        for category in categories:
            label = category.slug
            questions = category.active_questions
            if not category.is_active:
                self.stdout.write(f"{label}: pasif, atlandı ({len(questions)} aktif soru).")
                continue

            if len(questions) != C.POOL_SIZE_PER_CATEGORY:
                errors.append(
                    f"{label}: {len(questions)} aktif soru var "
                    f"(tam {C.POOL_SIZE_PER_CATEGORY} olmalı)."
                )
            for question in questions:
                if question.choice_count != C.CHOICES_PER_QUESTION:
                    errors.append(
                        f"{label}: soru #{question.pk} {question.choice_count} şıklı "
                        f"(tam {C.CHOICES_PER_QUESTION} olmalı)."
                    )
                if question.correct_count != 1:
                    errors.append(
                        f"{label}: soru #{question.pk} {question.correct_count} doğru şıklı "
                        "(tam 1 olmalı)."
                    )

            warning = difficulty_mix_warning(Counter(q.difficulty for q in questions), label)
            if warning:
                warnings.append(warning)
            placeholders = sum(q.text.startswith(PLACEHOLDER_PREFIX) for q in questions)
            if placeholders:
                warnings.append(f"{label}: {placeholders} yer tutucu soru var.")

            if not any(e.startswith(f"{label}:") for e in errors):
                self.stdout.write(self.style.SUCCESS(f"{label}: {len(questions)} soru, geçerli."))

        for warning in warnings:
            self.stderr.write(self.style.WARNING(warning))
        if strict:
            errors.extend(warnings)
        if errors:
            raise CommandError("\n".join(errors))
        self.stdout.write(self.style.SUCCESS("Soru havuzu geçerli."))
