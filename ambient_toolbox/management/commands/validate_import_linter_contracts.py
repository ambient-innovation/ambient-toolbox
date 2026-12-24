import sys

from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    """
    Checks whether the import-linter contract file is still in sync with the current settings
    configuration and exits with a non-zero status when it is outdated.
    """

    help = "Validates that import-linter contracts are up to date."

    def handle(self, *args, **options):
        # Imports are deferred so projects without the optional `import-linter` extra
        # can load the management command list without a tomlkit ImportError.
        try:
            import tomlkit  # noqa: F401, PLC0415
        except ImportError as e:
            raise CommandError(
                "The 'validate_import_linter_contracts' command requires the optional 'import-linter' extra. "
                "Install it with: pip install ambient-toolbox[import-linter]"
            ) from e

        from ambient_toolbox.import_linter.services import ImportLinterContractService  # noqa: PLC0415

        service = ImportLinterContractService()
        is_valid = service.validate_contracts()

        if is_valid:
            print("\033[32mImport-linter contracts successfully validated. Keep on importing.\033[0m")
        else:
            print(
                "\033[31mImport-linter contracts out of date! Please run "
                "'python manage.py update_import_linter_contracts'.\033[0m"
            )

        # 0 = success, 1 = error
        sys.exit(not is_valid)
