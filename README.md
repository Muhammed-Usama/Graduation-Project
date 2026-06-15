<div align="center">

# 🔐 Sub-lZer0 Security Platform

**An AI-powered security reconnaissance & vulnerability management platform**

[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18+-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://reactjs.org/)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org/)
[![MySQL](https://img.shields.io/badge/MySQL-8.0+-4479A1?style=for-the-badge&logo=mysql&logoColor=white)](https://mysql.com/)
[![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)

*Graduation Project — Faculty of Computers & Information*

</div>

---

## 📖 Overview

**Sub-lZer0** is a full-stack security reconnaissance platform that automates the process of scanning, analyzing, and reporting web vulnerabilities. It combines a powerful **FastAPI** backend with a modern **React** dashboard, integrating AI providers (Google Gemini, OpenAI, Ollama) to generate intelligent scan plans and human-readable vulnerability reports.

### What it does

- 🎯 **Automated Recon** — Runs tools like Nuclei to discover subdomains, open ports, live hosts, and URLs
- 🤖 **AI-Powered Planning** — Uses LLMs to decide which tools to run and in what order
- 📊 **Rich Dashboard** — Visualizes scan results, vulnerabilities by severity, and security scores
- 📋 **Report Generation** — Produces structured JSON reports with AI-written summaries
- 🔔 **Email Notifications** — Sends styled scan-completion emails to admins
- 🔐 **JWT Authentication** — Secure multi-user access with role-based permissions

---

## 🏗️ Architecture

```
Sub-lZer0/
├── app/                        # FastAPI Backend
│   ├── auth/                   # JWT authentication & user management
│   ├── scans/                  # Scan engine, runner, scheduler
│   ├── recon/                  # Recon agent (planner, orchestrator, parsers)
│   │   ├── planner/            # Rules engine + AI planner
│   │   ├── orchestrator/       # Tool executor
│   │   ├── parsers/            # Output parsers (Nuclei, etc.)
│   │   ├── normalizer/         # Data normalization
│   │   └── reporting/          # AI report generation
│   ├── reports/                # Report storage & retrieval API
│   ├── notifications/          # Real-time notification system
│   └── db/                     # SQLAlchemy database layer
├── migrations/                 # Alembic database migrations
├── security-dashboard/         # React Frontend
│   └── src/
│       ├── pages/              # Dashboard, Scans, Reports, Admin, etc.
│       ├── components/         # Reusable UI components
│       ├── context/            # Auth, Theme, Notification contexts
│       └── services/           # API service layer
├── requirements.txt
└── .env.example
```

---

## ✨ Features

| Feature | Description |
|---|---|
| 🔐 **JWT Auth** | Secure login, registration, role-based access control |
| 🔍 **Scan Engine** | Schedule, run, and monitor security scans in real-time |
| 🤖 **AI Planner** | Supports Google Gemini, OpenAI, Ollama, and HuggingFace |
| 📊 **Dashboard** | Live stats: subdomains, open ports, live hosts, vulnerabilities |
| 🚨 **Vuln Tracking** | Critical / High / Medium / Low severity classification |
| 📋 **Reports** | Paginated report viewer with download support |
| 🔔 **Notifications** | In-app + email alerts on scan completion |
| 🌙 **Dark Mode** | Full light/dark theme support |
| 📱 **Responsive** | Works on desktop and tablet |

---

## 🛠️ Tech Stack

### Backend
- **[FastAPI](https://fastapi.tiangolo.com/)** — High-performance Python web framework
- **[SQLAlchemy](https://sqlalchemy.org/)** + **[Alembic](https://alembic.sqlalchemy.org/)** — ORM & migrations
- **[PyMySQL](https://pymysql.readthedocs.io/)** — MySQL connector
- **[Passlib](https://passlib.readthedocs.io/)** + **[bcrypt](https://pypi.org/project/bcrypt/)** — Password hashing
- **[python-jose](https://python-jose.readthedocs.io/)** — JWT tokens
- **[Google GenAI](https://ai.google.dev/)** / **[OpenAI](https://openai.com/)** — AI planning & reporting

### Frontend
- **[React 18](https://reactjs.org/)** — UI framework
- **[Tailwind CSS](https://tailwindcss.com/)** — Utility-first styling
- **[React Router](https://reactrouter.com/)** — Client-side routing
- **[Recharts](https://recharts.org/)** — Data visualization

---

## 🚀 Getting Started

### Prerequisites

- Python **3.10+**
- Node.js **16+** and npm
- MySQL **8.0+** (or MariaDB)
- Git

---

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/sub-lzer0.git
cd sub-lzer0
```

---

### 2. Backend Setup

#### a. Create the database

```sql
CREATE DATABASE recondb CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

#### b. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in your values — at minimum:

```env
SECRET_KEY=your-very-long-random-secret-key
DATABASE_URL=mysql+pymysql://root:yourpassword@localhost:3306/recondb
```

> 💡 Generate a secure key: `python -c "import secrets; print(secrets.token_hex(64))"`

#### c. Install Python dependencies

```bash
pip install -r requirements.txt
```

#### d. Run database migrations

```bash
alembic upgrade head
```

#### e. Start the backend server

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The API will be available at → **http://localhost:8000**  
Swagger docs → **http://localhost:8000/docs**

---

### 3. Frontend Setup

```bash
cd security-dashboard
npm install
npm start
```

The dashboard will open at → **http://localhost:3000**

---

## 🔑 Environment Variables

Copy `.env.example` to `.env` and configure:

| Variable | Required | Description |
|---|---|---|
| `SECRET_KEY` | ✅ | JWT signing secret (min 32 chars) |
| `DATABASE_URL` | ✅ | MySQL connection string |
| `AI_PROVIDER` | ✅ | `google` / `openai` / `ollama` / `auto` |
| `GOOGLE_API_KEY` | ⚡ | Required if using Google Gemini |
| `OPENAI_API_KEYS` | ⚡ | Required if using OpenAI |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | ❌ | JWT expiry (default: 30) |
| `FAIL_ON_DB_UNAVAILABLE` | ❌ | Crash on DB failure (default: 0) |
| `NUCLEI_MAX_TARGETS` | ❌ | Max scan targets (default: 100) |
| `SMTP_HOST` / `SMTP_USER` | ❌ | Email notification settings |

See [`.env.example`](./.env.example) for the full list.

---

## 📡 API Reference

### Authentication

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/auth/register` | Register a new user |
| `POST` | `/auth/login` | Login (form data) |
| `POST` | `/auth/login/json` | Login (JSON body) |
| `GET` | `/auth/me` | Get current user info |

### Scans

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/scans/` | List all scans |
| `POST` | `/scans/` | Create a new scan |
| `GET` | `/scans/{id}` | Get scan details |
| `GET` | `/scans/{id}/status` | Real-time scan status |
| `DELETE` | `/scans/{id}` | Delete a scan |

### Reports

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/reports/` | List reports (paginated) |
| `GET` | `/reports/{id}` | Get report details |
| `GET` | `/reports/{id}/download` | Download full report (JSON) |

> 📚 Full interactive documentation: **http://localhost:8000/docs**

---


## 🗄️ Database Schema

The platform uses the following core tables:

- **`users`** — User accounts with hashed passwords and roles
- **`scans`** — Scan jobs with status, target, and configuration
- **`scan_results`** — Per-scan findings and metadata
- **`reports`** — Generated security reports linked to scans
- **`notifications`** — In-app notification records

Run `alembic upgrade head` to apply all migrations automatically.

---

## 🤖 AI Provider Configuration

The platform supports multiple AI backends. Set `AI_PROVIDER` in your `.env`:

| Provider | Env Key | Notes |
|---|---|---|
| **Google Gemini** | `GOOGLE_API_KEY` | Recommended — fast & accurate |
| **OpenAI** | `OPENAI_API_KEYS` | GPT-4o or compatible |
| **Ollama** | `OLLAMA_BASE_URL` | Local LLM, no API key needed |
| **HuggingFace** | `HF_TOKEN` | Via Novita or similar |
| **auto** | — | Auto-detects from available keys |

---

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Commit your changes: `git commit -m "feat: add your feature"`
4. Push to the branch: `git push origin feature/your-feature`
5. Open a Pull Request

---



<div align="center">

⭐ If you find this project useful, please give it a star!

</div>