# MY DESK — Personal Management System

**MY DESK** is a free, offline-first Windows desktop application built with Python, PySide6, and SQLite for individual tutors and small tuition centres. It brings two managers together in one place: **Tuition Manager** and **Finance Manager**.

## Current Version

The latest released version is **V1.1.0** (from `app/version.py`). **V1.2** is currently in progress on `develop/v1.2`, introducing the Warm Sand redesign, Light / Dark / System themes, and the new Home page.

## Version History

- **V1.0:** Tuition Manager, student records, fee management, batch management, attendance, dashboards, and backup and restore.
- **V1.1 (Released):** Finance Manager with accounts, transfers, income and expense transactions, recycle bin, investments, dashboard, and monthly/yearly reports. Fee fixes (advance payments, missed months), duplicate and date validation, safer backup and restore, and startup backup.
- **V1.2 (In Progress):** Full UI redesign with the Warm Sand look, Light / Dark / System themes (`Settings > Appearance`), a new Home page with quick actions, and moving from popup windows to pages.

## Features

### Home Page
- Time-of-day greeting (`Good morning`, `Good afternoon`, `Good evening`) with today's date underneath.
- Four quick-action buttons: **+ Add student**, **+ Record payment**, **+ Mark attendance**, and **+ Add transaction**.
- **Tuition** and **Finance** summary cards:
  - Tuition shows active student and batch counts, **Expected** (Net Fees), **Collected**, **Outstanding**, and this month's **Attendance** percentage. Tuition fee totals on Home are **all-time** and match the Fees screen (Payment Dashboard).
  - Finance shows active account and investment counts along with this month's **Earning**, **Expense**, **Savings**, and **Transactions** count (excluding own-account transfers).
- **Needs your attention:** Highlights up to three items (unpaid fees, unmarked attendance for today's scheduled batches, or missing/old backups), or shows an `"All caught up"` message when nothing is pending.
- **This week:** Lists the next four days with today highlighted, showing scheduled batches, holidays, and teacher leave from the calendar.

### Tuition Manager
- **Student Management:** Register, view, search, edit, and activate/deactivate students, with individual profiles and payment history.
- **Fee Management:** Track monthly tuition fees, record payments, handle advance credit and carried-over dues, apply individual or bulk fee waivers, and view payment summaries.
- **Batch Management:** Create batches, assign or transfer students while keeping assignment history, and manage weekly schedules.
- **Attendance & Calendar:** Record daily attendance by batch, manage holidays, teacher leave, and batch cancellations, and view student/batch attendance reports and rankings.
- **Backup & Restore:** Automatic daily backup at startup (keeping the newest 10 backups), manual backups, integrity verification before restoring, and automatic safety backups before restore.

### Finance Manager
- **Accounts & Transfers:** Create and manage cash and bank accounts, track balances, and transfer funds between own accounts without counting transfers as income or expense.
- **Transactions & Recycle Bin:** Record and edit income and expense transactions (preventing negative account balances) and soft-delete or restore entries from the Recycle Bin.
- **Investments:** Track stocks, mutual funds, fixed deposits, and other holdings with purchases, sales, manual valuations, and realized profit/loss.
- **Dashboards & Reports:** Financial Position, Available Balance, Investment Value, monthly/yearly income, expense, and savings summaries, annual charts, and category breakdowns.

### Themes
- Built around the **Warm Sand** palette with **Light**, **Dark**, and **System** (Windows color-scheme matching) modes.
- Switch themes live in **Settings > Appearance** (initial default is `dark` unless changed).

### Workspace & Settings
- Collapsible sidebar navigation across **Home**, **Tuition Manager**, **Finance Manager**, and **Settings**.
- **Settings** page to switch appearance (`Light`, `Dark`, `System`), pick the startup page, inspect database location and size, and open Backup & Restore.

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

When running from source, the database is stored under `data/my_desk.db`, and backups are stored in `backups/` inside the active data directory.

The database is stored locally on your computer. Create regular backups and keep copies of important backups in a separate safe location.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| PySide6 | Desktop graphical interface |
| SQLite | Local database |
| Matplotlib | Finance annual charts |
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

Run the automated test suite from the project root (with `.venv` activated):

```powershell
python -m pytest
```

The current test suite passes with **731 passed** tests (plus 39 subtests).

## Branch Flow

- `master`: Stable production branch.
- `release/vX.Y`: Shipped release branches (for example, `release/v1.0` and `release/v1.1`).
- `develop/vX.Y`: Work in progress for an upcoming release (for example, `develop/v1.2`).
- `feature/*`: Focused branches for single tasks (for example, `feature/theme-system` and `feature/home-page`).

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

The current installer script in the repository is `MY_DESK_V1.1.iss`, which can be opened and compiled using Inno Setup 7. (The earlier installer filename `MY_DESK_V1.0.iss` applied to V1.0 only.)

## Project Structure

```text
MY_DESK/
│
├── app/
│   ├── database/
│   │   ├── __init__.py
│   │   ├── backup_service.py
│   │   ├── database_check.py
│   │   ├── db.py
│   │   ├── test_backup_service.py
│   │   └── test_database_migrations.py
│   │
│   ├── modules/
│   │   ├── finance/
│   │   ├── home/
│   │   ├── settings/
│   │   └── tuition/
│   │
│   ├── ui/
│   │   ├── components/
│   │   │   ├── __init__.py
│   │   │   ├── attention_row.py
│   │   │   ├── module_card.py
│   │   │   ├── quick_action_bar.py
│   │   │   ├── stat_card.py
│   │   │   └── week_row.py
│   │   ├── __init__.py
│   │   ├── formatting.py
│   │   ├── styles.py
│   │   ├── theme.py
│   │   ├── test_formatting.py
│   │   └── test_theme.py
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

Generated databases, backups, build folders (`build/`, `dist/`, `Output/`), and `.venv/` are excluded from Git version control via `.gitignore`.

## License

No open-source license has been specified yet. All rights and usage permissions should be considered reserved unless a license is added.

---

**Built with Python, PySide6, and SQLite.**
