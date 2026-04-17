# HRMS - Human Resource Management System

A web-based HRMS with **face recognition attendance** powered by ArcFace/InsightFace and FAISS. Employees check in and out via a webcam kiosk, and admins manage employees, attendance records, and reports through a dashboard.

## Features

- **Admin Dashboard** — Overview of employees, attendance stats, and recent activity
- **Employee Management** — Add, edit, delete employees with department/position tracking
- **Face Enrollment** — Enroll employee faces via webcam for biometric attendance
- **Face Recognition Kiosk** — Employees check in/out by looking at a camera (ArcFace + FAISS)
- **Attendance Tracking** — Automatic (face-verified) and manual attendance marking
- **Reports** — Per-employee attendance summaries with present/absent/face-verified counts
- **Payroll & Settings** — Placeholder pages for future modules

## Tech Stack

| Layer       | Technology                              |
|-------------|-----------------------------------------|
| Backend     | Python 3.11, Flask                      |
| Database    | MySQL 8.0                               |
| Face AI     | InsightFace (ArcFace buffalo_l model)   |
| Search      | FAISS (Facebook AI Similarity Search)   |
| Vision      | OpenCV, NumPy                           |
| Frontend    | Jinja2 templates, HTML/CSS              |

## Prerequisites

- **Python 3.10+** (3.11 recommended)
- **MySQL 8.0+**
- **Webcam** (for face enrollment and kiosk)
- **Docker & Docker Compose** (for Docker setup only)

---

## Running with Docker (Recommended)

This is the easiest way to get started. Docker handles MySQL, model downloads, and all dependencies.

### 1. Clone the repository

```bash
git clone <repository-url>
cd hrms_project
```

### 2. Start the application

```bash
docker compose up --build
```

This will:
- Build the Python app image and install all dependencies
- Download the ArcFace `buffalo_l` model during build
- Start a MySQL 8.0 container with the schema auto-initialized
- Start the web app on port **5000**

### 3. Access the app

- **Admin Panel**: http://localhost:5000
- **Kiosk (Face Check-in)**: http://localhost:5000/kiosk

### 4. Default admin credentials

```
Username: admin
Password: admin123
```

### 5. Stop the application

```bash
docker compose down
```

To also remove the database volume (reset all data):

```bash
docker compose down -v
```

### Docker environment variables

These are pre-configured in `docker-compose.yml` and can be customized:

| Variable         | Default              | Description                     |
|------------------|----------------------|---------------------------------|
| `SECRET_KEY`     | `hrms-docker-secret-key` | Flask session secret key    |
| `DB_HOST`        | `db`                 | MySQL host (Docker service name)|
| `DB_USER`        | `root`               | MySQL user                      |
| `DB_PASSWORD`    | `hrms_root_pass`     | MySQL password                  |
| `DB_NAME`        | `hrms_data`          | Database name                   |
| `FLASK_DEBUG`    | `true`               | Enable Flask debug mode         |
| `FACE_MODEL`     | `buffalo_l`          | InsightFace model name          |
| `FACE_THRESHOLD` | `0.4`                | Face match similarity threshold |

### Docker ports

| Service | Host Port | Container Port |
|---------|-----------|----------------|
| Web App | 5000      | 5000           |
| MySQL   | 3307      | 3306           |

---

## Running without Docker

### 1. Clone the repository

```bash
git clone <repository-url>
cd hrms_project
```

### 2. Set up MySQL

Install and start MySQL 8.0, then create the database and tables:

```bash
mysql -u root -p < init.sql
```

Or manually in the MySQL shell:

```sql
SOURCE init.sql;
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

Activate it:

- **Windows:**
  ```bash
  venv\Scripts\activate
  ```
- **Linux/macOS:**
  ```bash
  source venv/bin/activate
  ```

### 4. Install dependencies

```bash
pip install Cython==3.0.11
pip install -r requirements.txt
```

> **Note:** Cython must be installed first as it is a build dependency for some packages.

### 5. Configure environment variables

Create a `.env` file in the project root:

```env
SECRET_KEY=your-secret-key-here
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=hrms_data
FLASK_DEBUG=true
FACE_MODEL=buffalo_l
FACE_THRESHOLD=0.4
```

Or export them directly in your shell:

```bash
export SECRET_KEY=your-secret-key-here
export DB_HOST=localhost
export DB_USER=root
export DB_PASSWORD=your_mysql_password
export DB_NAME=hrms_data
```

### 6. Create the face photos directory

```bash
mkdir -p static/faces
```

### 7. Run the application

```bash
python app.py
```

The app will:
1. Connect to MySQL (retries up to 30 times if the database is not ready)
2. Create a default admin account (`admin` / `admin123`) if none exists
3. Download the ArcFace model on first run (~300MB, one-time download)
4. Build the FAISS face index from enrolled employees
5. Start the Flask server on http://localhost:5000

### 8. Access the app

- **Admin Panel**: http://localhost:5000
- **Kiosk (Face Check-in)**: http://localhost:5000/kiosk

Default credentials: `admin` / `admin123`

---

## Project Structure

```
hrms_project/
├── app.py                  # Flask application (routes, auth, attendance logic)
├── face_service.py         # Face recognition service (ArcFace, FAISS)
├── requirements.txt        # Python dependencies
├── Dockerfile              # Docker image definition
├── docker-compose.yml      # Docker Compose (web + MySQL)
├── init.sql                # Database schema and sample data
├── .env                    # Environment variables (create manually)
├── static/                 # CSS files and face photos
│   ├── *.css
│   └── faces/              # Enrolled face thumbnails (auto-generated)
└── templates/              # Jinja2 HTML templates
    ├── base.html
    ├── login.html
    ├── dashboard.html
    ├── employees.html
    ├── kiosk.html
    ├── attendance.html
    ├── reports.html
    ├── payroll.html
    └── settings.html
```

## Usage Guide

1. **Login** as admin at http://localhost:5000
2. **Add employees** via the Employees page (name, email, department, position)
3. **Enroll faces** — click the camera icon on an employee card, allow webcam access, and capture their face
4. **Open the Kiosk** at http://localhost:5000/kiosk on a shared device
5. Employees **check in/out** by facing the camera — the system recognizes them and records attendance
6. **View attendance** records filtered by date, or mark attendance manually
7. **View reports** for per-employee attendance summaries

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `No face detected` during enrollment | Ensure good lighting, face the camera directly, remove obstructions |
| `Face not recognized` at kiosk | Re-enroll the employee's face, or lower `FACE_THRESHOLD` (e.g., `0.3`) |
| MySQL connection errors | Verify MySQL is running and `.env` credentials are correct |
| Slow first startup | The ArcFace model (~300MB) downloads on first run — subsequent starts are fast |
| `Cython` build errors | Install Cython separately first: `pip install Cython==3.0.11` |
