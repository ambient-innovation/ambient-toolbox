from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    """
    Regenerates the import-linter contract file from the current settings configuration,
    ensuring the contracts stay in sync with the project structure.
    """

    help = "Updates import-linter contracts from the settings configuration."

    def handle(self, *args, **options):
        # Imports are deferred so projects without the optional `import-linter` extra
        # can load the management command list without a tomlkit ImportError.
        try:
            import tomlkit  # noqa: F401, PLC0415
        except ImportError as e:
            raise CommandError(
                "The 'update_import_linter_contracts' command requires the optional 'import-linter' extra. "
                "Install it with: pip install ambient-toolbox[import-linter]"
            ) from e

        from ambient_toolbox.import_linter.services import ImportLinterContractService  # noqa: PLC0415

        service = ImportLinterContractService()
        service.update_contracts()
