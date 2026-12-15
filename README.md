# MY DESK — Personal Management System

**MY DESK** is a free Windows desktop application built with Python, PySide6, and SQLite.

It provides a simple, practical way to manage tuition students, payments, batches, attendance, and records without relying on spreadsheets.

## Version 1.0

MY DESK V1.0 focuses on tuition management and is designed for individual tutors and small tuition centres.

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
- Create database backups.
- View available backups.
- Restore data from a selected backup.
- Automatically create a safety backup before restoring.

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

The project uses PyInstaller to package the application.

Example build command:

```powershell
python -m PyInstaller --noconfirm --clean --onefile --windowed --name MY_DESK --icon my_desk_icon.ico --add-data "my_desk_icon.ico;." --paths . app\main.py
```

The installer script is provided as:

`MY_DESK_V1.0.iss`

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
│   │   └── tuition/
│   │
│   └── main.py
│
├── data/
├── dist/
├── MY_DESK.spec
├── MY_DESK_V1.0.iss
├── my_desk_icon.ico
├── requirements.txt
├── .gitignore
└── README.md
```

Generated databases, backups, and build artifacts are excluded from Git version control.

## Development Roadmap

- **V1.0:** Tuition Manager, student records, fee management, batch management, attendance, dashboards, and backup/restore.
- **V1.1:** Planned Finance Manager and additional improvements.

## License

No open-source license has been specified yet. All rights and usage permissions should be considered reserved unless a license is added.

---

**Built with Python, PySide6, and SQLite.**