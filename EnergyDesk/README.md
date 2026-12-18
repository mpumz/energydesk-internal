ENERGYDESK - INSTALL AND RUN

REQUIREMENTS
Windows and Python 3.13 or newer, installed from python.org with the Windows
Python launcher. Internet is needed for the first installation only.

FIRST INSTALLATION
1. Clone the private repository or download and extract its ZIP.
2. Open the EnergyDesk folder in the extracted repository.
3. Open the folder and double-click Install-EnergyDesk.cmd.
4. Wait until installation is complete.
5. Open LOCAL_LOGIN.txt. It contains your generated username and password.
6. Double-click Start-EnergyDesk.cmd.
7. Open http://127.0.0.1:8765 in your browser and sign in.
8. Change the initial password under Users & permissions before staff use.
   Keep LOCAL_LOGIN.txt private.

EVERYDAY USE
Double-click Start-EnergyDesk.cmd. There is no need to install again.
Keep the server window open while using the application.
If the browser does not open, visit http://127.0.0.1:8765 yourself.
To stop the server, press Ctrl+C in its window. Closing the browser does not stop it.

WHAT TO USE
- Projects: edit projects and view their linked rural institutions.
- Rural institutions: choose the project using the Project name dropdown.
- Districts: names have been cleaned to remove case-only duplicates.
- Transformers and Lines: select project/institution names rather than numeric IDs.
- Reports & exports: create weekly snapshots and download Excel or Word reports.
- Users & permissions: administrators create users. Add users to Editors to allow
  changes. Other ordinary users can read and export.
- Your profile menu contains Sign out.

PROJECT LINKS
Only unique project-name-and-district matches are linked automatically.
Blank, unmatched and ambiguous references need staff review. See
data\project_link_review.json. Original project-reference text is preserved.
Each institution can select one project; a project can serve several institutions.

BACKUPS
The live database is data\energy.sqlite3. Do not delete or replace it after use begins.
The data\.secret file contains this installation's security key. Keep it private.
Administrators can download a database backup from Reports & exports.
For a complete backup, stop the server and copy the entire EnergyDesk folder to
a separate drive. This preserves data, accounts, the security key and the original
reference report. Test recovery from your backups.
An automatic database backup is made in data\backups before the data upgrade.

TROUBLESHOOTING
- "py is not recognized": install Python 3.13 or newer with its Windows launcher,
  then run Install-EnergyDesk.cmd again.
- Package download failed: check internet access and retry the installer.
- "Port/address already in use": the application may already be running.
  Try http://127.0.0.1:8765 instead of opening another server window.
- The browser cannot connect: check that the server window is open without errors.
- Forgotten password: an administrator can reset it through Users & permissions.
  For the only administrator, run .venv\Scripts\python.exe manage.py changepassword admin
  in Command Prompt from the EnergyDesk folder.

OFFICE LAN
The default setup runs on this computer only. For staff on other PCs, ask your IT
administrator to configure the server's LAN address, allowed hostnames, HTTPS and
firewall rules. See TECHNICAL_NOTES.md. Staff use the server's LAN URL in a browser;
they must not open or copy the database file for shared use.

IMPORTANT
The web app and Access alternative have separate databases and do not synchronise.
This update cleans the web app's own districts and applies the same project-linking
rules. Later edits made only in Access are not copied into the web app.
Previously saved weekly reports remain unchanged historical snapshots.
