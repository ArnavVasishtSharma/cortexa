# Cortexa — Multi-Tenant RAG-as-a-Service Platform

**Cortexa** is a multi-tenant Retrieval-Augmented Generation (RAG) platform designed to help organizations interact intelligently with their private knowledge bases. It transforms internal documents and organizational information into a searchable, conversational AI experience.

**GitHub Repository:** [ArnavVasishtSharma/Cortexa](https://github.com/ArnavVasishtSharma/cortexa)

## The Problem It Solves

Organizations often have large amounts of information stored across internal documents, PDFs, DOCX files, and other resources. Finding relevant information quickly can be inefficient and time-consuming.

Cortexa addresses this problem by providing a document ingestion and retrieval pipeline that enables users to ask natural-language questions and receive context-aware responses grounded in their organization's knowledge base.

## Key Features

- **Multi-Tenant Architecture:** Organization-level data isolation using a schema-per-tenant PostgreSQL architecture.
- **Role-Based Access Control (RBAC):** Permission management for client administrators and regular users.
- **End-to-End RAG Pipeline:**
  - **Document Upload:** Supports PDF, DOCX, and TXT documents.
  - **Document Ingestion:** Processes documents, extracts content, and divides it into manageable chunks.
  - **Vectorization:** Generates embeddings and stores them using PostgreSQL with pgvector.
  - **Retrieval and Generation:** Retrieves relevant document context to generate grounded AI responses.
- **Conversational AI:** Natural-language interaction with an organization's private knowledge base.
- **Automated Tenant Onboarding:** Programmatic tenant schema provisioning and database migration.
- **Cloud Deployment:** Designed for deployment using AWS and Docker.

## Architectural Highlights

### 1. Schema-per-Tenant Isolation

Each organization operates within its own PostgreSQL schema. This provides logical separation of tenant data and supports organization-specific data management.

### 2. Dynamic Schema Management

The platform supports automated tenant provisioning. When a new organization is onboarded, the application creates its dedicated schema and executes the required database migrations.

### 3. Asynchronous Backend

Built using **FastAPI** and **asyncpg**, the backend uses asynchronous request handling to support concurrent API operations and improve application responsiveness.

### 4. Decoupled RAG Services

Document ingestion, vectorization, retrieval, and response generation are separated into logical services, making the system easier to maintain and extend.

## Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python, FastAPI |
| Database | PostgreSQL, pgvector, SQLAlchemy (Async) |
| AI / ML | LangChain, OpenAI API, Google Generative AI API |
| Cloud & DevOps | AWS, Docker |
| Authentication | JWT, Passlib |
| Database Connectivity | asyncpg |

## Getting Started

### Prerequisites

- Python 3.10+
- PostgreSQL 12+
- PostgreSQL extensions: `pgvector` and `uuid-ossp`
- OpenAI or Google Generative AI API credentials
- Docker (recommended)

### 1. Clone the Repository

```bash
git clone https://github.com/ArnavVasishtSharma/cortexa.git
cd cortexa
```

### 2. Set Up the Environment

Create and activate a virtual environment:

```bash
python -m venv venv

# macOS / Linux
source venv/bin/activate

# Windows
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file in the project root:

```bash
cp .env.example .env
```

Configure the required environment variables:

```env
# Database
DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST:PORT/DATABASE_NAME

# Authentication
JWT_SECRET_KEY=your_strong_secret_key_here

# AI Provider API Keys
OPENAI_API_KEY=your_openai_api_key
GOOGLE_API_KEY=your_google_api_key

# SMTP Configuration
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=your-email@example.com
SMTP_PASS=your-email-password
FROM_EMAIL=no-reply@example.com
```

**Important:** Never commit your `.env` file or expose API keys, database credentials, or authentication secrets.

### 4. Set Up the Database

The application uses a public schema for global platform data and dynamically provisions tenant-specific schemas.

Connect to PostgreSQL:

```bash
psql -U postgres
```

Create the database and enable the required extensions:

```sql
CREATE DATABASE crm_rag_db;

\c crm_rag_db

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "vector";
```

The application handles public schema initialization during startup.

### 5. Run the Application

Start the FastAPI development server:

```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

Once running, access:

- **Backend:** http://localhost:8000
- **API Documentation:** http://localhost:8000/docs

## Running Tests

The repository includes integration tests for important application functionality, including document uploads and the RAG pipeline.

Ensure the backend is running and configure valid authentication credentials before executing the tests.

```bash
python test_rag_complete.py
python test_upload.py
```

## API Endpoints

The backend exposes API routes organized by functionality:

| Endpoint | Description |
|---|---|
| `/api/auth` | User authentication, signup, login, and organization creation |
| `/api/users` | Tenant user management |
| `/api/categories` | Document category management |
| `/api/kb` | Knowledge base operations, document uploads, and RAG queries |
| `/admin/...` | Platform administration |

For the complete API reference, start the application and visit `/docs`.

## Project Attribution

Cortexa is an independently maintained continuation of the RedAgent backend project.

**Original Project Author:** Pratik Sontakke  
**Original Repository:** [pratiksontakke/redagent-backend](https://github.com/pratiksontakke/redagent-backend)  
**Original Project Website:** [redagent.dev](https://redagent.dev)

The original project and its contributions are acknowledged with respect to the permission granted for this continuation.

**Maintainer:** Arnav Vasisht Sharma  
**GitHub:** [@ArnavVasishtSharma](https://github.com/ArnavVasishtSharma)

---

*Built around the idea of making organizational knowledge accessible through secure, context-aware AI.*

## Setup notes

- `pip install -r requirements.txt` (versions are pinned; `requirements-dev.txt` adds the test tools).
- PostgreSQL needs the `vector` extension (`CREATE EXTENSION vector;`).
- Required environment variables: `DATABASE_URL`, `JWT_SECRET_KEY`, `GOOGLE_API_KEY` or `OPENAI_API_KEY`, and
  `PLATFORM_ADMIN_KEY` (sent as the `X-Platform-Key` header to call `/api/admin/*`; those routes return 403 if it is unset).
  Optional: `GEMINI_CHAT_MODEL`, `OPENAI_CHAT_MODEL`.
- Embeddings are 768-dimensional (`gemini-embedding-001` or `text-embedding-3-small`). Documents embedded with an older
  model must be deleted and re-uploaded, because vectors from different models cannot be compared.
- `create-organization` now requires the `otp` the user received from `/api/auth/signup`.
- Tests: `pytest` against a PostgreSQL database with pgvector (see the header of `tests/test_fixes.py`).
