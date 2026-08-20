"""W0 naming/numbering scheme.

TC-W0-017 (URS-W0-014) — the recorded series are applied estate-wide and legacy
Qcadoo trigger numbers stay queryable in `legacy_refs`. Decision: ADR-011.

The decision-note and wiring checks run offline (no site); the behavioural checks
request the `site` fixture and are skipped where no Frappe site is available.
"""

from __future__ import annotations

import ast
import re

import pytest

# Formats pinned by ADR-011; the app registry lives in `rheinwerk_mes.setup.naming` and
# is read through the connected site, because the offline CI job has no Frappe.
NAMING = "rheinwerk_mes.setup.naming"
LEGACY = "rheinwerk_mes.manufacturing_core.legacy_numbers"
WORK_ORDER_SERIES = "PO-.YYYY.-.####."
BATCH_SERIES = "BATCH-.{plant}.-.####."
HANDLING_UNIT_SERIES = "HU-.####."

DECISION_NOTE = "docs/adr/ADR-011-naming-numbering.md"
SETUP_ENTRY_POINT = f"{NAMING}.setup_naming"
QCADOO_NUMBER = "000123/2025"


def _module_constant(path, name):
	tree = ast.parse(path.read_text(encoding="utf-8"))
	for node in ast.walk(tree):
		if isinstance(node, ast.Assign) and any(
			isinstance(target, ast.Name) and target.id == name for target in node.targets
		):
			return ast.literal_eval(node.value)
	raise AssertionError(f"{name} not assigned in {path}")


def test_tc_w0_017_decision_note_records_every_series(repo_root):
	"""TC-W0-017 step 1 (URS-W0-014 AC-1): the naming decision note exists and records
	the batch, production-order and handling-unit formats."""
	note = (repo_root / DECISION_NOTE).read_text(encoding="utf-8")
	for series in (WORK_ORDER_SERIES, BATCH_SERIES, HANDLING_UNIT_SERIES):
		assert series in note


def test_tc_w0_017_registry_matches_the_decision_note(repo_root):
	"""URS-W0-014: code and decision note cannot drift — the registry is the note's table."""
	naming = repo_root / "rheinwerk_mes/setup/naming.py"
	assert _module_constant(naming, "WORK_ORDER_SERIES") == WORK_ORDER_SERIES
	assert _module_constant(naming, "BATCH_SERIES") == BATCH_SERIES
	assert _module_constant(naming, "HANDLING_UNIT_SERIES") == HANDLING_UNIT_SERIES


def test_tc_w0_017_series_are_applied_by_committed_code(repo_root):
	"""URS-W0-014: the series are asserted on install and on migration, never by hand."""
	hooks = repo_root / "rheinwerk_mes/hooks.py"
	assert _module_constant(hooks, "after_install") == SETUP_ENTRY_POINT
	assert _module_constant(hooks, "after_migrate") == SETUP_ENTRY_POINT


def test_tc_w0_017_legacy_numbers_are_queryable_over_the_api(repo_root):
	"""URS-W0-014 AC-2: resolving a legacy number is an API, not a manual DB lookup."""
	tree = ast.parse((repo_root / "rheinwerk_mes/manufacturing_core/legacy_numbers.py").read_text())
	whitelisted = {
		node.name
		for node in tree.body
		if isinstance(node, ast.FunctionDef)
		and any(
			isinstance(decorator, ast.Call)
			and isinstance(decorator.func, ast.Attribute)
			and decorator.func.attr == "whitelist"
			for decorator in node.decorator_list
		)
	}
	assert {"get_legacy_refs", "find_by_legacy_identifier"} <= whitelisted


def test_tc_w0_017_registered_series_render_the_fixture_identifiers(site):
	"""TC-W0-017 step 1 (URS-W0-014 AC-1): the registry covers batch, production order
	and handling unit, and renders exactly the identifiers the URS/TST fixtures name."""
	registry = site.get_attr(f"{NAMING}.SERIES")
	assert registry == {
		"Work Order": WORK_ORDER_SERIES,
		"Batch": BATCH_SERIES,
		"Handling Unit": HANDLING_UNIT_SERIES,
	}
	preview = site.get_attr(f"{NAMING}.preview")
	assert preview(BATCH_SERIES, {"plant": "A"}, counter=1) == "BATCH-A-0001"
	assert preview(HANDLING_UNIT_SERIES, {}, counter=1) == "HU-0001"
	assert re.fullmatch(r"PO-\d{4}-0001", preview(WORK_ORDER_SERIES, {}, counter=1))


def test_tc_w0_017_production_order_series_is_applied(site):
	"""TC-W0-017 step 1 (URS-W0-014 AC-1): the anchor `Work Order` names from
	`PO-.YYYY.-.####.`, applied through a committed Property Setter."""
	assert site.get_attr(f"{NAMING}.is_applicable")("Work Order", WORK_ORDER_SERIES)
	naming_series = site.get_meta("Work Order").get_field("naming_series")
	assert naming_series.default == WORK_ORDER_SERIES
	assert naming_series.options.splitlines()[0] == WORK_ORDER_SERIES
	assert site.db.exists(
		"Property Setter",
		{"doc_type": "Work Order", "field_name": "naming_series", "property": "default"},
	)


def test_tc_w0_017_batch_and_handling_unit_series_are_deferred_not_forgotten(site):
	"""ADR-011: a series is applied by the wave that lands its entity, so W0 leaves the
	batch/handling-unit series registered but unapplied while their schema is absent."""
	is_applicable = site.get_attr(f"{NAMING}.is_applicable")
	assert site.get_attr(f"{NAMING}.series_dependencies")(BATCH_SERIES) == ["plant"]
	for doctype, series in (("Batch", BATCH_SERIES), ("Handling Unit", HANDLING_UNIT_SERIES)):
		if is_applicable(doctype, series):
			assert site.get_meta(doctype).get_field("naming_series").default == series


@pytest.fixture
def legacy_api(site):
	"""The app module under test; imported through the site fixture because it needs frappe."""
	from rheinwerk_mes.manufacturing_core import legacy_numbers

	return legacy_numbers


@pytest.fixture
def migrated_order(site):
	"""A Plant A production order carrying its Qcadoo trigger number.

	Uses the seeded fixture order PO-2026-0001 where the site has it, so the test
	reads the real migrated record rather than a throwaway one.
	"""
	name = site.db.get_value("Work Order", {"name": ("like", "PO-%")}, "name", order_by="name")
	if not name:
		pytest.skip("no production order on this site; seed the programme fixtures first")
	return site.get_doc("Work Order", name)


def test_tc_w0_017_work_order_carries_the_legacy_refs_mapping(site):
	"""URS-W0-014 AC-2: the mapping is a Custom Field on the anchor, not a fork."""
	field = site.get_meta("Work Order").get_field("legacy_refs")
	assert field.fieldtype == "Table"
	assert field.options == "Legacy Ref"
	assert site.db.exists("Custom Field", {"dt": "Work Order", "fieldname": "legacy_refs"})


def test_tc_w0_017_legacy_trigger_number_stays_queryable(site, legacy_api, migrated_order):
	"""TC-W0-017 step 2 (URS-W0-014 AC-2): the Qcadoo trigger number 000123/2025 of a
	migrated Plant A order is visible on the record and resolvable back to it."""
	assert legacy_api.is_qcadoo_trigger_number(QCADOO_NUMBER)
	assert legacy_api.parse_qcadoo_trigger_number(QCADOO_NUMBER) == (123, 2025)

	legacy_api.record_legacy_ref(
		"Work Order", migrated_order.name, "Qcadoo", QCADOO_NUMBER, source_entity="orders_order"
	)
	refs = legacy_api.get_legacy_refs("Work Order", migrated_order.name)
	assert (QCADOO_NUMBER, "Qcadoo") in [(row["source_identifier"], row["source_system"]) for row in refs]
	assert legacy_api.find_by_legacy_identifier(QCADOO_NUMBER, doctype="Work Order") == [
		{"doctype": "Work Order", "name": migrated_order.name, "source_system": "Qcadoo"}
	]

	# Re-migrating the plant must not grow the mapping.
	assert legacy_api.record_legacy_ref("Work Order", migrated_order.name, "Qcadoo", QCADOO_NUMBER) is False
	assert len(legacy_api.get_legacy_refs("Work Order", migrated_order.name)) == len(refs)


def test_tc_w0_017_duplicate_legacy_refs_are_rejected(site, legacy_api, migrated_order):
	"""URS-W0-014 AC-2: one identifier per source system, so a legacy number resolves
	to exactly one canonical record."""
	order = site.get_doc("Work Order", migrated_order.name)
	for _ in range(2):
		order.append("legacy_refs", {"source_system": "Qcadoo", "source_identifier": QCADOO_NUMBER})
	with pytest.raises(site.ValidationError):
		order.save(ignore_permissions=True)


def test_tc_w0_017_non_trigger_identifiers_are_refused(site, legacy_api):
	"""A number that is not `<sequence>/<year>` is reported, never coerced."""
	assert not legacy_api.is_qcadoo_trigger_number("PO-2026-0001")
	with pytest.raises(site.ValidationError):
		legacy_api.parse_qcadoo_trigger_number("PO-2026-0001")
