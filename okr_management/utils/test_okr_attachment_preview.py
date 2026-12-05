import frappe
from frappe.tests.utils import FrappeTestCase

from okr_management.attachment_preview import get_spreadsheet_preview


class TestOKRAttachmentPreview(FrappeTestCase):
	def _create_duplicate_files(self, owners):
		file_names = []
		for owner in owners:
			file_doc = frappe.get_doc(
				{
					"doctype": "File",
					"file_name": "okr-duplicate-preview.csv",
					"is_private": 1,
					"content": "title,value\nrow,1\n",
				}
			).insert(ignore_permissions=True)
			frappe.db.set_value("File", file_doc.name, "owner", owner, update_modified=False)
			file_names.append(file_doc.name)
		frappe.db.commit()
		return file_names

	def _delete_files(self, file_names):
		if file_names:
			frappe.db.delete("File", {"name": ["in", file_names]})
		frappe.db.commit()

	def test_duplicate_file_url_checks_each_file_permission(self):
		file_names = []
		previous_user = frappe.session.user
		try:
			frappe.set_user("Administrator")
			file_names = self._create_duplicate_files(
				("authorized-preview@example.com", "blocked-preview@example.com")
			)

			frappe.set_user("authorized-preview@example.com")
			file_url = frappe.db.get_value("File", file_names[0], "file_url")
			preview = get_spreadsheet_preview(file_url)
			self.assertEqual(preview["rows"], [["title", "value"], ["row", "1"]])
		finally:
			frappe.set_user("Administrator")
			self._delete_files(file_names)
			frappe.set_user(previous_user)

	def test_duplicate_file_url_denies_when_no_file_is_readable(self):
		file_names = []
		previous_user = frappe.session.user
		try:
			frappe.set_user("Administrator")
			file_names = self._create_duplicate_files(
				("blocked-preview@example.com", "also-blocked-preview@example.com")
			)
			frappe.set_user("authorized-preview@example.com")
			file_url = frappe.db.get_value("File", file_names[0], "file_url")
			self.assertRaises(frappe.PermissionError, get_spreadsheet_preview, file_url)
		finally:
			frappe.set_user("Administrator")
			self._delete_files(file_names)
			frappe.set_user(previous_user)
