# EnergyDesk Internal

This private repository contains the EnergyDesk web application and the Microsoft Access alternative. Both include operational records, including contact information. Limit repository access to authorised staff.

## Web application

On Windows, install Python 3.13 or newer with the Python launcher. Open `EnergyDesk`, run `Install-EnergyDesk.cmd`, then read the locally generated `LOCAL_LOGIN.txt`. Run `Start-EnergyDesk.cmd` and open http://127.0.0.1:8765. Change the initial password before staff use. See `EnergyDesk/README.txt` and `EnergyDesk/TECHNICAL_NOTES.md` for details and LAN deployment guidance.

## Microsoft Access

Open `AccessDesk/EnergyDesk_fe.accdb` in Microsoft Access. Keep the `Data` folder beside it. Read `AccessDesk/START_HERE.html` for setup and LAN sharing. Each user should have a local front end linked to the shared back end. Access may require you to review and enable the VBA content yourself.

## Data and security

The two applications use independent databases and do not synchronise. Web accounts, session data and local secrets are excluded from this snapshot. Installation generates a new administrator account. Keep credentials and live backups outside Git. Do not expose the local web server to the internet without a reviewed deployment configuration.

Treat database changes as operational data. Back up live systems separately and coordinate updates before replacing databases.
