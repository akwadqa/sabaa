"""Every string the Employee Workspace shows has an Arabic translation in sabaa/locale/ar.po."""

import re
from pathlib import Path
from unittest import TestCase

from babel.messages.pofile import read_po
from frappe import get_app_path

from sabaa.sabaa.employee_workspace.employee_record import SECTIONS

# The context of sabaa.employee_workspace.translate() in workspace.js.
TRANSLATION_CONTEXT = "Employee Workspace"

# Translated by the apps they come from, or only shown in English (the renewal form follows HR's format).
TRANSLATED_ELSEWHERE = frozenset(
	("Loading...", "Not Saved", "Save", "Saved", "Cancel", "None", "Rename", "New Name")
)
SOURCES = (
	"public/js/employee_workspace/*.js",
	"sabaa/page/employee_workspace/*.js",
	"sabaa/employee_workspace/[!t]*.py",
	"sabaa/doctype/employee_workspace_settings/[!t]*.py",
	"sabaa/doctype/employee_reference/[!t]*.py",
)
STRING = r'"((?:[^"\\]|\\.)*)"'
# __("text"), __("text", [...]) and __("text", null, "context") in JavaScript; _("text") in Python.
JS_CALL = re.compile(r"__\(\s*" + STRING + r'(?:\s*,\s*(?:null|\[[^\]]*\])\s*,\s*"([^"]+)")?')
PY_CALL = re.compile(r"\b_\(\s*" + STRING)


def get_catalogue() -> set[tuple[str, str | None]]:
	with open(Path(get_app_path("sabaa", "locale", "ar.po")), "rb") as po_file:
		return {
			(message.id, message.context) for message in read_po(po_file) if message.id and message.string
		}


def get_used_strings() -> set[tuple[str, str | None]]:
	app = Path(get_app_path("sabaa"))
	used = set()
	for pattern in SOURCES:
		for path in app.glob(pattern):
			text = path.read_text()
			if path.suffix == ".js":
				used |= {(message, context or None) for message, context in JS_CALL.findall(text)}
			else:
				used |= {(message, None) for message in PY_CALL.findall(text)}
	used |= {(title, TRANSLATION_CONTEXT) for _key, title, _columns in SECTIONS}
	return {(message, context) for message, context in used if message not in TRANSLATED_ELSEWHERE}


class TestArabicCatalogue(TestCase):
	def test_every_page_string_has_arabic(self):
		catalogue = get_catalogue()
		plain = {message for message, _context in catalogue}

		# A string asked for with a context falls back to its plain translation.
		missing = {
			(message, context)
			for message, context in get_used_strings()
			if (message, context) not in catalogue and message not in plain
		}

		self.assertEqual(missing, set())
