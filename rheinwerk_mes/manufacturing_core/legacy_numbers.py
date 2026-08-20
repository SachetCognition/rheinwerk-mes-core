"""Legacy identifier preservation (URS-W0-014 AC-2).

ADR-011 keeps platform-native Frappe naming series in the primary key, so a
migrated record's legacy number lives in its `legacy_refs` child table. This
module is the only way migration code and the desk write and read that mapping:

* `record_legacy_ref` attaches a source identifier idempotently — re-running an
  extractor never duplicates a row;
* `validate_legacy_refs` (a `doc_events` validate hook) keeps the mapping
  unambiguous: one identifier per source system per record;
* `get_legacy_refs` / `find_by_legacy_identifier` make the number queryable from
  the desk and from reconciliation reports, in both directions.

The Qcadoo trigger numbers this replaces are built by the database itself
(`mes_db_en.sql:1044`, `:1140-1183`) as `<sequence>/<year>`, e.g. "000123/2025".
"""

from __future__ import annotations

import re

import frappe
from frappe import _
from frappe.utils import now

#: Shape of a Qcadoo trigger-generated number: zero-padded sequence, slash, year.
QCADOO_TRIGGER_NUMBER = r"^(?P<sequence>\d{1,10})/(?P<year>\d{4})$"

QCADOO = "Qcadoo"


def is_qcadoo_trigger_number(identifier: str) -> bool:
	"""True for identifiers the Qcadoo DB triggers issued, e.g. "000123/2025"."""
	return bool(re.match(QCADOO_TRIGGER_NUMBER, identifier or ""))


def parse_qcadoo_trigger_number(identifier: str) -> tuple[int, int]:
	"""Split a Qcadoo trigger number into (sequence, year); raises on any other shape.

	Migration code sorts and reconciles on the numeric parts, never on the string,
	because the legacy sequence is zero-padded.
	"""
	match = re.match(QCADOO_TRIGGER_NUMBER, identifier or "")
	if not match:
		frappe.throw(_("{0} ist keine Qcadoo-Triggernummer (Format 000123/2025).").format(identifier))
	return int(match.group("sequence")), int(match.group("year"))


def validate_legacy_refs(doc, method: str | None = None) -> None:
	"""One identifier per source system per record (`doc_events` validate hook)."""
	seen: set[tuple[str, str]] = set()
	for row in doc.get("legacy_refs") or []:
		key = (row.source_system, row.source_identifier)
		if key in seen:
			frappe.throw(
				_("Legacy-Referenz {0}/{1} ist doppelt erfasst.").format(
					row.source_system, row.source_identifier
				)
			)
		seen.add(key)


def record_legacy_ref(
	doctype: str,
	name: str,
	source_system: str,
	source_identifier: str,
	source_entity: str | None = None,
	migrated_on: str | None = None,
) -> bool:
	"""Preserve a source identifier on a migrated record; True when a row was added.

	Idempotent: an identifier already recorded for the same source system is left
	untouched, so re-migrating a plant never grows the mapping.
	"""
	doc = frappe.get_doc(doctype, name)
	if not doc.meta.get_field("legacy_refs"):
		frappe.throw(_("{0} führt keine Legacy-Referenzen.").format(_(doctype)))
	if any(
		row.source_system == source_system and row.source_identifier == source_identifier
		for row in doc.get("legacy_refs") or []
	):
		return False
	doc.append(
		"legacy_refs",
		{
			"source_system": source_system,
			"source_entity": source_entity,
			"source_identifier": source_identifier,
			"migrated_on": migrated_on or now(),
		},
	)
	doc.save(ignore_permissions=True)
	return True


@frappe.whitelist()
def get_legacy_refs(doctype: str, name: str) -> list[dict]:
	"""Every source identifier of one record, oldest migration first."""
	return frappe.get_all(
		"Legacy Ref",
		filters={"parenttype": doctype, "parent": name},
		fields=["source_system", "source_entity", "source_identifier", "migrated_on"],
		order_by="idx asc",
	)


@frappe.whitelist()
def find_by_legacy_identifier(source_identifier: str, doctype: str | None = None) -> list[dict]:
	"""Resolve a legacy number (e.g. a Qcadoo "000123/2025") to canonical records."""
	filters = {"source_identifier": source_identifier}
	if doctype:
		filters["parenttype"] = doctype
	return frappe.get_all(
		"Legacy Ref",
		filters=filters,
		fields=["parenttype as doctype", "parent as name", "source_system"],
		order_by="parenttype asc, parent asc",
	)
