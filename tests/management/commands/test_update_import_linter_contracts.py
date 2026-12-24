import importlib
import sys
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from ambient_toolbox.import_linter.services import ImportLinterContractService


class UpdateImportLinterContractsCommandTest(SimpleTestCase):
    @mock.patch.object(ImportLinterContractService, "update_contracts")
    def test_management_command_called(self, mocked_update_contracts):
        call_command("update_import_linter_contracts")

        mocked_update_contracts.assert_called_with()


class ImportLinterCommandsWithoutExtraTest(SimpleTestCase):
    """The commands are discoverable without the import-linter extra, issue #65."""

    def test_command_module_imports_without_tomlkit(self):
        for module_name in (
            "ambient_toolbox.management.commands.update_import_linter_contracts",
            "ambient_toolbox.management.commands.validate_import_linter_contracts",
        ):
            with self.subTest(module=module_name):
                with mock.patch.dict(sys.modules):
                    sys.modules["tomlkit"] = None
                    sys.modules.pop(module_name, None)
                    sys.modules.pop("ambient_toolbox.import_linter.services", None)

                    importlib.import_module(module_name)

    def test_command_reports_the_missing_extra(self):
        with mock.patch.dict(sys.modules, {"tomlkit": None, "ambient_toolbox.import_linter.services": None}):
            with self.assertRaisesMessage(CommandError, "requires the optional 'import-linter' extra"):
                call_command("update_import_linter_contracts")
