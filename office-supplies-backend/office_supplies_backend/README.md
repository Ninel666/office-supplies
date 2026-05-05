# Office Supplies Procurement and Inventory Management System - Backend

Flask + MySQL + Redis based backend for office supplies management.

## Tech Stack

- **Framework**: Flask 3.0
- **Database**: MySQL 8.0 + SQLAlchemy ORM
- **Cache/Lock**: Redis (distributed lock)
- **Auth**: JWT (Flask-JWT-Extended)

## Quick Start

### 1. Install Dependencies
```bash
cd office_supplies_backend
pip install -r requirements.txt
```

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env file with your database password
```

### 3. Initialize Database
```bash
# First run init.sql in MySQL

# Initialize base data
flask init-data
```

### 4. Run Server
```bash
python run.py
# Server runs at http://localhost:5000
```

## Default Account

- Username: `admin`
- Password: `admin123`

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/auth/login | Login |
| POST | /api/auth/register | Register |
| GET | /api/supply/list | Get supplies |
| POST | /api/procurement/requests | Create request |
| POST | /api/procurement/requests/{id}/approve | Approve |
| POST | /api/inventory/stock-in | Stock in |
| POST | /api/inventory/stock-out | Stock out |
| GET | /api/admin/dashboard | Dashboard |

## Core Algorithms

### Dual Lock for Concurrent Control
```
Redis SET NX (outer lock) + MySQL FOR UPDATE (inner lock)
```

### Approval State Machine
```
0(Submitted) → 10(Dept Review) → 20(Admin Review) → 30(Completed)
```

### Stock Alert (Sliding Average)
```
Safety Stock = Daily Avg Consumption × Lead Time Days
```
