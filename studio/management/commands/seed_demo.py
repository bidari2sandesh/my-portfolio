from django.core.management.base import BaseCommand

from studio.premium_demo_seed import PremiumDemoSeeder


class Command(BaseCommand):
    help = "Reset non-system demo data and generate premium wedding demo content."

    def add_arguments(self, parser):
        parser.add_argument(
            "--seed",
            type=int,
            default=20260415,
            help="Deterministic seed for the premium demo generator.",
        )

    def handle(self, *args, **options):
        result = PremiumDemoSeeder(stream=self.stdout, seed=options["seed"]).run()
        self.stdout.write(
            self.style.SUCCESS(
                (
                    f"Premium demo data ready: {result.client_count} clients, "
                    f"{result.booking_count} events, {result.photo_count} photos, "
                    f"{result.video_count} videos."
                )
            )
        )
        self.stdout.write(
            self.style.SUCCESS(
                "Exports: " + ", ".join(result.export_paths)
            )
        )
