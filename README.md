# MY DESK – Personal Management System

MY DESK is a free, Windows desktop-based Personal Management System built with Python, PySide6, and SQLite.

The goal of this project is to provide a simple, practical alternative to managing everyday administrative work through spreadsheets.

## Features

### Tuition Manager

- **Student Management**
  - Register new students.
  - View and search student records.
  - Edit student profiles.
  - Manage active and inactive students.

- **Fee Management**
  - Track monthly tuition fees.
  - Record student payments.
  - Manage outstanding dues.
  - Handle advance payments and credit.
  - Individual and bulk fee waivers.
  - View payment history.

- **Batch Management**
  - Create and manage batches.
  - Assign students to batches.
  - Transfer students between batches.
  - Configure batch schedules.
  - Manage schedule changes.

- **Attendance Management**
  - Record student attendance.
  - Manage holidays and class cancellations.
  - Generate student attendance reports.
  - View batch attendance reports and rankings.
  - Monitor attendance statistics.

- **Dashboards and Reports**
  - Attendance dashboard.
  - Payment dashboard.
  - Fee collection and outstanding summaries.
  - Student payment summaries.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| PySide6 | Desktop graphical interface |
| SQLite | Local database |
| pytest | Automated testing |

## Requirements

- Windows 10 or Windows 11
- Python 3.14.6 (development version used for this project)
- pip

### Python Dependencies

Project dependencies are listed in [`requirements.txt`](requirements.txt).

Install all required packages using:

```bash
python -m pip install -r requirements.txt
```

## Installation

1. Clone the repository:

   ```bash
   git clone https://github.com/PsychcoCandy/MY_DESK.git
   ```

2. Navigate into the project directory:

   ```bash
   cd MY_DESK
   ```

3. Create a virtual environment:

   ```bash
   python -m venv .venv
   ```

4. Activate the virtual environment in PowerShell:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

5. Install dependencies:

   ```bash
   python -m pip install PySide6 pytest
   ```

## Running the Application

From the project root directory, run:

```bash
python -m app.main
```

## Running Tests

Run the automated test suite using:

```bash
python -m pytest
```

## Project Structure

```text
MY_DESK/
│
├── app/
│   ├── database/
│   │   ├── db.py
│   │   └── database_check.py
│   │
│   ├── modules/
│   │   └── tuition/
│   │       ├── Student Management
│   │       ├── Fee Management
│   │       ├── Batch Management
│   │       ├── Attendance Management
│   │       └── Payment Dashboard
│   │
│   └── main.py
│
├── backups/
├── data/
├── docs/
├── tests/
├── .gitignore
└── README.md
```

## Database

MY DESK uses SQLite for local data storage.

The application's database files are stored in the `data/` directory and are excluded from Git version control.

## Development Status

MY DESK is an actively developed personal software project.

The Tuition Manager is the primary implemented module. A Finance Manager is planned for future development.

## License

No open-source license has been specified yet.

---

**Built with Python, PySide6, and SQLite.**