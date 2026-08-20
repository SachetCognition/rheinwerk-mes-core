"""Frappe app hooks for the consolidated Rheinwerk MES.

Anchor ERPNext DocTypes are never forked — every absorbed behaviour is registered
here as a doc_event, workflow, custom field or Property Setter owned by
`rheinwerk_mes`.
"""

app_name = "rheinwerk_mes"
app_title = "Rheinwerk MES Core"
app_publisher = "Rheinwerk Chemie GmbH"
app_description = "Consolidated Manufacturing Execution System for centralised chemical operations"
app_license = "Proprietary"

RHEINWERK_MODULES = [
	"Manufacturing Core",
	"Execution Gating",
	"Genealogy",
	"Quality",
	"Warehouse",
	"Recipe ISA88",
	"Regulatory Hazmat",
	"Integration",
]

# Fixtures exported with the app: the Custom Fields and Property Setters through
# which `rheinwerk_mes` extends anchor DocTypes without forking them (W0-8: the
# `legacy_refs` mapping and the canonical naming series, URS-W0-014).
fixtures = [
	{"dt": "Custom Field", "filters": [["module", "in", RHEINWERK_MODULES]]},
	{"dt": "Property Setter", "filters": [["module", "in", RHEINWERK_MODULES]]},
]

# The naming/numbering scheme is a MES decision (ADR-011), so it is (re)asserted on
# install and on every migration rather than configured once on a site.
after_install = "rheinwerk_mes.setup.naming.setup_naming"
after_migrate = "rheinwerk_mes.setup.naming.setup_naming"

doc_events = {
	# W1: execution-gating hooks are appended here.
	"Work Order": {
		"validate": "rheinwerk_mes.manufacturing_core.legacy_numbers.validate_legacy_refs",
	},
}
