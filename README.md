# MedDiag Web

Sistema web full-stack de apoio ao raciocínio diagnóstico médico, com gestão multiusuário de pacientes, motor de diagnóstico por sintomas e mapa corporal interativo.

> ⚠️ **Aviso importante:** este é um projeto de estudo/portfólio técnico. O MedDiag **não substitui avaliação médica profissional** e não deve ser utilizado para diagnóstico real de pacientes.

---

## ✨ Funcionalidades

- **Motor de diagnóstico por sintomas** — base de conhecimento com **123 condições** catalogadas (83 físicas + 40 de saúde mental), cada uma com sintomas ponderados, condições mínimas de correspondência e sugestões de tratamento.
- **Mapa corporal interativo (SVG)** — localização de dor/sintomas diretamente sobre uma figura humana, com exportação em PNG.
- **Autenticação JWT completa** — registro, login, confirmação de e-mail, recuperação/redefinição de senha e proteção contra força bruta (bloqueio progressivo por credencial + rate limiting por IP via SlowAPI).
- **Multiusuário com isolamento total de dados** — cada usuário só acessa seus próprios pacientes e diagnósticos.
- **Criptografia em repouso** — campos sensíveis do paciente (CPF, RG, telefone, endereço, observações clínicas) criptografados com Fernet (AES + HMAC autenticado), com suporte a rotação de chave.
- **Exportação de relatórios em PDF** — ficha do paciente e detalhamento de diagnóstico.
- **Trilha de auditoria** — registro de acessos a dados de pacientes.
- **Dashboard e estatísticas** — histórico de diagnósticos e visão geral de uso.
- **Backup automático do banco de dados** — agendador interno (APScheduler) opcional ou execução via cron/script, com política de retenção configurável (diário, semanal, manual).
- **Tema claro/escuro**.
- **Migrations versionadas** com Alembic.

---

## 🏗️ Arquitetura e stack

```
meddiag-web/
├── backend/          # API REST (FastAPI)
│   ├── app/
│   │   ├── routers/       # auth, pacientes, diagnostico, catalogo, auditoria
│   │   ├── models.py      # Usuario, Paciente, Diagnostico, tokens, auditoria, backup...
│   │   ├── schemas.py     # Schemas Pydantic
│   │   ├── engine.py      # Motor de diagnóstico por sintomas
│   │   ├── mapa_corporal.py
│   │   ├── crypto.py      # Criptografia de campos sensíveis (Fernet)
│   │   ├── security.py    # Hash de senha, JWT
│   │   ├── brute_force.py
│   │   ├── rate_limit.py
│   │   ├── backup.py / scheduler.py
│   │   ├── pdf_export.py
│   │   ├── audit.py
│   │   └── Sintomas.json  # Base de conhecimento (123 doenças)
│   ├── migrations/    # Alembic
│   ├── scripts/       # run_backup.py
│   └── tests/         # pytest (auditoria, backup, força bruta, e-mail, criptografia, senha)
└── frontend/          # SPA (React 19 + Vite)
    └── src/
        ├── pages/         # Login, Registro, Dashboard, Pacientes, Histórico, Estatísticas...
        ├── components/    # AppLayout, BodyMap, SeletorPaciente, AuthShell, ui
        ├── context/       # AuthContext
        └── lib/           # api.js, pdf.js, bodyMapRegions.js
```

**Backend:** Python · FastAPI · SQLAlchemy · Alembic · SlowAPI (rate limiting) · APScheduler · python-jose (JWT) · bcrypt · cryptography (Fernet) · ReportLab (PDF/PNG)

**Frontend:** React 19 · Vite · React Router 7 · Axios · Lucide Icons

**Banco de dados:** SQLite por padrão (facilmente trocável por PostgreSQL via `DATABASE_URL`, já usando SQLAlchemy + Alembic)

---

## 🚀 Como rodar localmente

### Pré-requisitos
- Python 3.11+
- Node.js 18+
- (Opcional) `libcairo2` instalado no sistema, necessário apenas para o endpoint de exportação PNG do mapa corporal (`reportlab.graphics.renderPM`). Sem isso, o restante da aplicação funciona normalmente e esse endpoint específico retorna erro 503 com instruções.

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # ajuste os valores conforme necessário
alembic upgrade head            # aplica as migrations e cria o schema do banco

uvicorn app.main:app --reload
```

A API sobe em `http://localhost:8000` — documentação interativa (Swagger) em `http://localhost:8000/docs`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

A aplicação sobe em `http://localhost:5173`.

### Variáveis de ambiente principais (backend/.env)

| Variável | Descrição |
|---|---|
| `JWT_SECRET_KEY` | Chave secreta para assinatura dos tokens JWT |
| `DATABASE_URL` | String de conexão do banco (SQLite por padrão) |
| `CORS_ORIGINS` | Origens permitidas (URL do frontend) |
| `FRONTEND_URL` | Base para montar links de e-mail (reset de senha, confirmação) |
| `SMTP_HOST` / `SMTP_USER` / `SMTP_PASSWORD` | Envio de e-mail (se vazio, e-mails são apenas logados — útil em dev) |
| `ENCRYPTION_KEY` | Chave Fernet para criptografia dos dados sensíveis do paciente |
| `BACKUP_SCHEDULER_ENABLED` | Ativa o agendador interno de backups (`true`/`false`) |

Veja `backend/.env.example` para a lista completa e comentada.

---

## 🧪 Testes

```bash
cd backend
pytest
```

Cobertura inclui: auditoria, backup, proteção contra força bruta, verificação de e-mail, criptografia de campos sensíveis e fluxo de redefinição de senha.

---

## ☁️ Deploy (opção gratuita)

Sugestão de stack sem custo para portfólio/demonstração:

- **Frontend:** [Vercel](https://vercel.com) ou [Netlify](https://netlify.com) — build estático do Vite, deploy automático via GitHub.
- **Backend:** [Render](https://render.com) (free tier) — suporta FastAPI nativamente. O serviço gratuito "dorme" após 15 min de inatividade (cold start de 30–60s na requisição seguinte).
- **Banco de dados:** um Postgres gerenciado gratuito à parte, como [Neon](https://neon.tech) ou [Supabase](https://supabase.com) (evita a expiração de 90 dias do Postgres free do próprio Render). Basta apontar `DATABASE_URL` — o restante do código já usa SQLAlchemy + Alembic, sem necessidade de alterações.

---

## 📄 Licença

Este projeto está licenciado sob a [MIT License](LICENSE) — © 2026 JCSM-Techno-Red.
