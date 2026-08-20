"""Property Setters owned by `rheinwerk_mes` (never anchor-schema edits).

Anchor DocTypes are configured through Property Setters attributed to a
`rheinwerk_mes` module, which is what the `fixtures` hook in `hooks.py` filters
on, so the substrate stays byte-identical to upstream.
"""

from __future__ import annotations

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

MANUFACTURING_CORE = "Manufacturing Core"


def set_property(
	doctype: str,
	fieldname: str | None,
	property_name: str,
	value: str,
	property_type: str,
	module: str = MANUFACTURING_CORE,
	for_doctype: bool = False,
) -> str:
	"""Create/replace a Property Setter and attribute it to a `rheinwerk_mes` module."""
	setter = make_property_setter(
		doctype,
		fieldname,
		property_name,
		value,
		property_type,
		for_doctype=for_doctype,
		validate_fields_for_doctype=False,
	)
	frappe.db.set_value("Property Setter", setter.name, "module", module)
	return setter.name
