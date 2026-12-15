"""Load categories and questions from the question bank files (docs §2, §12).

- Categories are created when missing; existing ones are never changed, so
  admin edits survive.
- A category's questions are loaded only while it has no questions at all.
  Without --if-empty, a category that already has questions is an error;
  with --if-empty (used by the pre-deploy job) it is skipped silently.
- --placeholders (development only) fills categories that have no bank file
  yet with generated placeholder questions. Once a real bank file exists for
  such a category, its placeholders are replaced by the real questions.
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import ProtectedError

from apps.quiz import constants as C
from apps.quiz.models import Category, Choice, Question
from apps.quiz.question_bank import (
    QuestionBankError,
    QuestionData,
    load_categories,
    load_questions,
    questions_file,
    validate_questions,
)

PLACEHOLDER_PREFIX = "[Yer tutucu]"


def placeholder_questions(category_name: str) -> list[QuestionData]:
    questions = []
    number = 0
    for difficulty, count in C.POOL_DIFFICULTY_MIX.items():
        for _ in range(count):
            number += 1
            questions.append(
                QuestionData(
                    text=f"{PLACEHOLDER_PREFIX} {category_name} sorusu {number}",
                    code="",
                    difficulty=difficulty,
                    choices=("Doğru", "Yanlış 1", "Yanlış 2", "Yanlış 3"),
                    answer=0,
                )
            )
    return questions


class Command(BaseCommand):
    help = "Soru bankası dosyalarından kategorileri ve soruları yükler."

    def add_arguments(self, parser):
        parser.add_argument(
            "--if-empty",
            action="store_true",
            help="Zaten sorusu olan kategorileri hata vermeden atla (dağıtım işi için).",
        )
        parser.add_argument(
            "--category",
            action="append",
            dest="categories",
            metavar="SLUG",
            help="Yalnızca bu kategoriyi yükle (birden fazla verilebilir).",
        )
        parser.add_argument(
            "--placeholders",
            action="store_true",
            help="Soru dosyası olmayan kategorilere yer tutucu sorular ekle (yalnızca DEBUG).",
        )

    def handle(self, *args, if_empty: bool, categories: list[str] | None, placeholders: bool, **kw):
        if placeholders and not settings.DEBUG:
            raise CommandError("--placeholders yalnızca DEBUG=True iken kullanılabilir.")

        try:
            bank_categories = load_categories()
        except QuestionBankError as exc:
            raise CommandError(str(exc)) from exc

        if categories:
            unknown = set(categories) - {c.slug for c in bank_categories}
            if unknown:
                raise CommandError(f"Bilinmeyen kategori: {', '.join(sorted(unknown))}")
            bank_categories = [c for c in bank_categories if c.slug in categories]

        # Read and validate every file first: either all of it loads or nothing does.
        plan: list[tuple] = []
        for data in bank_categories:
            path = questions_file(data.slug)
            if path.exists():
                try:
                    questions = load_questions(path)
                except QuestionBankError as exc:
                    raise CommandError(str(exc)) from exc
                report = validate_questions(questions, data.slug)
                if not report.ok:
                    raise CommandError("\n".join(report.errors))
                for warning in report.warnings:
                    self.stderr.write(self.style.WARNING(warning))
                plan.append((data, questions, "dosya"))
            elif placeholders:
                plan.append((data, placeholder_questions(data.name), "yer tutucu"))
            else:
                plan.append((data, [], None))

        with transaction.atomic():
            for data, questions, source in plan:
                self._seed_category(data, questions, source, if_empty)

    def _seed_category(self, data, questions, source, if_empty: bool) -> None:
        category, created = Category.objects.get_or_create(
            slug=data.slug,
            defaults={
                "name": data.name,
                "icon": data.icon,
                "color": data.color,
                # A category without questions stays hidden until it gets some.
                "is_active": bool(questions),
            },
        )
        label = f"{category.slug}: "
        if created:
            self.stdout.write(f"{label}kategori oluşturuldu.")

        if not questions:
            self.stdout.write(f"{label}soru dosyası yok, atlandı.")
            return

        existing = category.questions.all()
        only_placeholders = (
            existing.exists() and not existing.exclude(text__startswith=PLACEHOLDER_PREFIX).exists()
        )
        if source == "dosya" and only_placeholders:
            # A real bank file arrived for a category filled with placeholders (development).
            try:
                deleted = existing.count()
                existing.delete()
            except ProtectedError as exc:
                raise CommandError(
                    f"{label}yer tutucu sorular oyunlarda kullanılmış, silinemedi. "
                    "Yerel veritabanını sıfırlayın (docker compose down -v)."
                ) from exc
            self.stdout.write(f"{label}{deleted} yer tutucu soru silindi.")

        if category.questions.exists():
            if if_empty:
                self.stdout.write(f"{label}zaten soruları var, atlandı.")
                return
            raise CommandError(
                f"{label}kategoride zaten soru var. Yalnızca eksik kategorileri yüklemek için "
                "--if-empty kullanın."
            )

        for item in questions:
            question = Question.objects.create(
                category=category,
                text=item.text,
                code_snippet=item.code,
                difficulty=item.difficulty,
            )
            Choice.objects.bulk_create(
                Choice(question=question, text=text, is_correct=(index == item.answer))
                for index, text in enumerate(item.choices)
            )
        if not category.is_active:
            category.is_active = True
            category.save(update_fields=["is_active"])
        self.stdout.write(self.style.SUCCESS(f"{label}{len(questions)} soru yüklendi ({source})."))
