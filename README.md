# MY DESK — Personal Management System

**MY DESK** is a free Windows desktop application built with Python, PySide6, and SQLite.

It provides a simple, practical way to manage tuition students, payments, batches, attendance, and records without relying on spreadsheets.

## Version 1.1

MY DESK V1.1 combines tuition management and personal finance management in one offline-first desktop app, along with application settings and automatic startup backups.

## Features

### Tuition Manager

#### Student Management
- Register new students.
- View, search, and edit student records.
- Manage active and inactive students.
- View individual student profiles and payment history.

#### Fee Management
- Track monthly tuition fees.
- Record student payments.
- Manage outstanding dues.
- Handle advance payments and credit.
- Apply individual and bulk fee waivers.
- View payment history and fee summaries.

#### Batch Management
- Create and manage batches.
- Assign students to batches.
- Transfer students between batches.
- Configure batch schedules.
- Track schedule changes and assignment history.

#### Attendance Management
- Record student attendance.
- Manage holidays and class cancellations.
- Generate student attendance reports.
- View batch attendance reports and rankings.
- Monitor attendance statistics.

#### Dashboards and Reports
- Attendance dashboard.
- Payment dashboard.
- Fee collection and outstanding summaries.
- Student payment summaries.

#### Backup and Restore
- Automatic daily backup at startup (before database migrations), keeping the newest 10 backups.
- Create database backups manually.
- View available backups and the backup folder path.
- Restore data from a verified MY DESK backup.
- Automatically create a safety backup before restoring.

### Finance Manager

#### Account Management
- Create and manage cash and bank accounts.
- Track individual account balances and active/inactive status.

#### Transactions & Recycle Bin
- Record income and expense transactions linked to accounts.
- Prevent expenses that would make an account balance negative.
- Edit transactions or soft-delete and restore them from the Recycle Bin.

#### Transfers
- Transfer funds between accounts while preserving non-negative balances.
- Edit, delete, and restore transfer records.

#### Investments
- Track stocks, mutual funds, fixed deposits, and other holdings.
- Record purchases, sales, and manual valuations.
- Automatically calculate holdings value and realized profit/loss.

#### Dashboards and Reports
- Financial Position, Available Balance, Investment Value, and realized profit/loss cards.
- Monthly and yearly income, expense, and savings summaries.
- Yearly category breakdowns including realized investment profits.

### Workspace & Settings
- Collapsible sidebar navigation across Dashboard, Tuition Manager, Finance Manager, and Settings.
- Settings page to configure the startup page, inspect database location and size, and open Backup & Restore.

## Installation

MY DESK is distributed as a Windows installer.

1. Download the latest MY DESK installer from the [GitHub Releases](https://github.com/PsychcoCandy/MY_DESK/releases) page.
2. Run the installer.
3. Follow the installation instructions.
4. Launch MY DESK from the Start Menu or desktop shortcut.

No separate Python installation is required to use the packaged application.

## Data Storage

MY DESK uses SQLite for local database storage.

For the installed Windows application, the database is stored in:

`%LOCALAPPDATA%\MY_DESK\my_desk.db`

Backup files are stored in the application's `backups` directory.

The database is stored locally on the computer. Users should create regular backups and keep copies of important backups in a separate safe location.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| PySide6 | Desktop graphical interface |
| SQLite | Local database |
| pytest | Automated testing |
| PyInstaller | Windows executable packaging |
| Inno Setup | Windows installer creation |

## Development Setup

To run MY DESK from source:

### Requirements
- Windows 10 or Windows 11 (64-bit).
- Python 3.14.6 (development environment used for this project).
- Git.

### 1. Clone the repository

```powershell
git clone https://github.com/PsychcoCandy/MY_DESK.git
```

### 2. Navigate into the project

```powershell
cd MY_DESK
```

### 3. Create a virtual environment

```powershell
python -m venv .venv
```

### 4. Activate the environment

```powershell
.\.venv\Scripts\Activate.ps1
```

### 5. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

To build the Windows executable, also install the packaging dependencies in `requirements-dev.txt`:

```powershell
python -m pip install -r requirements-dev.txt
```

### 6. Run the application

```powershell
python -m app.main
```

## Running Tests

Run the automated test suite:

```powershell
python -m pytest
```

## Building the Windows Application

The project uses PyInstaller (included in `requirements-dev.txt`) to package the application.

Install packaging dependencies if needed:

```powershell
python -m pip install -r requirements-dev.txt
```

Example build command:

```powershell
python -m PyInstaller --noconfirm --clean --onefile --windowed --name MY_DESK --icon my_desk_icon.ico --add-data "my_desk_icon.ico;." --paths . app\main.py
```

The installer script is provided as:

`MY_DESK_V1.1.iss`

It can be opened and compiled using Inno Setup 7.

## Project Structure

```text
MY_DESK/
│
├── app/
│   ├── database/
│   │   ├── db.py
│   │   ├── backup_service.py
│   │   └── test_backup_service.py
│   │
│   ├── modules/
│   │   ├── finance/
│   │   ├── settings/
│   │   └── tuition/
│   │
│   ├── main.py
│   ├── startup.py
│   └── version.py
│
├── data/
├── dist/
├── MY_DESK.spec
├── MY_DESK_V1.1.iss
├── my_desk_icon.ico
├── requirements.txt
├── requirements-dev.txt
├── .gitignore
└── README.md
```

Generated databases, backups, and build artifacts are excluded from Git version control.

## Development Roadmap

- **V1.0:** Tuition Manager, student records, fee management, batch management, attendance, dashboards, and backup/restore.
- **V1.1 (Released):** Finance Manager (accounts, transactions, transfers, investments, recycle bin), Settings page, automatic startup backup, collapsible sidebar, and reliability fixes.

## License

No open-source license has been specified yet. All rights and usage permissions should be considered reserved unless a license is added.

---

**Built with Python, PySide6, and SQLite.**