# EnergyDesk

Local internal records and reporting application. This installation uses a separate SQLite copy of the simplified database; it never connects to the original Access file.

## Run

On Windows with Python 3.13 or later, double-click `Start-EnergyDesk.cmd`. The first start installs dependencies, prepares authentication and opens http://127.0.0.1:8765. The server window must remain running. Internet is needed to install missing packages, not for ordinary use afterwards. Login details are in `LOCAL_LOGIN.txt`. Change the initial password in Users & permissions.

## Included

- Search, filter, paginate, add and edit projects, rural institutions and enquiries.
- Related transformer and line records, a shared district list and vehicle register.
- Current portfolio dashboard with district, technology and delivery-status breakdowns.
- Weekly report snapshots: district summary, physical completion and energisation, grid/solar/biogas/micro hydro sections, outstanding materials and vehicle performance/defects.
- Excel (.xlsx) and Word (.docx) exports for weekly reports and project, institution, enquiry, fleet, cost and data-quality reports. Register filters are honoured in exports.
- Imported historical report for 9–13 November 2026. Its Word export is the unchanged original; its Excel export contains all original tables.
- Django accounts, administrator/editor/viewer access, CSRF protection, change log and concurrent-edit warnings. Administrators can inspect change history directly in the database; it is not an exposed screen in this version.
- Administrator database-backup download on the report page. Backups include the database and original report. Restore with the app stopped by replacing `data/energy.sqlite3` from a backup; keep the `.secret` file private. Test restore before operational use.

## Data and reporting rules

The six simplified business tables are retained. `fleet` and `weekly_reports` support the new requested features; authentication/session tables and `change_log` are application infrastructure. Weekly snapshots store report content together rather than adding separate reporting tables for every section.

Additional fields on projects capture physical completion, target date, households, weekly progress, outstanding materials and cost currency. Institutions gain physical completion date. These start empty because the Access database did not contain those facts in a reliable project-level field. Fleet records were imported from the reference report and have `last_reviewed=2026-11-13`; review their current condition before issuing a new report.

New weekly reports are snapshots of the current registers, with dated events filtered to the selected period. Selecting an earlier week does not reconstruct historical statuses. Saved snapshots never change when a register changes. The supplied historical report is separate from the current registers; it does not alter project identities, dates or statuses.

The new Word layout follows the report's sections rather than duplicating its very wide tables: wide project tables become readable project blocks. Excel retains complete tabular detail. The supplied reference Word export is exact.

Currency is not inferred. Cost comparison only calculates variance for records with an explicit cost currency and two plain numeric amounts. Financial portfolio totals are deliberately omitted. Confirm budget and actual use the same currency. Legacy text and spelling are preserved; use the data-quality report to review them. Dates like 31 November in the reference remain unchanged in that reference.

There are no delete buttons: records can be corrected without accidentally removing referenced infrastructure. Sketch maps and membership lists are preserved text fields; this version does not include binary document uploads or outbound email.

## Accounts

Superusers administer users and groups. Assign users to Editors to allow register changes and weekly-report generation; all other authenticated users have read/export access. Do not import old Access passwords. Authentication records are new.

## LAN deployment

The running review binds to 127.0.0.1 only. For a deliberate LAN installation, set `ENERGY_BIND` to the server's LAN address and `ENERGY_HOSTS` to the exact hostname/IP values users will use, then start `py server.py`. Keep the database on the server's local disk. Use an HTTPS reverse proxy, configure secure cookies/HTTPS settings, establish backups to another device, and review permissions before staff use. Do not expose this review directly to the internet.

The local review uses SQLite for a self-contained, runnable handoff. For regular multi-user operational deployment, migrate the approved schema/data to PostgreSQL and run concurrency/restore tests. Existing SQL uses SQLite-specific schema inspection, so that migration requires a small data-access adjustment; changing only the Django connection string is insufficient.

## Technical references

- https://docs.djangoproject.com/en/6.0/howto/deployment/checklist/
- https://docs.pylonsproject.org/projects/waitress/en/stable/api.html

## Verification

Run `py manage.py check` and `py test_app.py`. Tests use a temporary database and cover register views, permissions, optimistic locking, saved report immutability, report export structure and original record counts.

The integration test additionally needs `openpyxl` to independently read the exported Excel files (`py -m pip install openpyxl`). Export generation itself uses standard OOXML and has no openpyxl runtime dependency. Word exports passed structural/open checks; final printed pagination could not be visually verified because the bundled LibreOffice renderer is unavailable on this host.
