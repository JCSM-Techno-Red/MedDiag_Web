# -*- coding: utf-8 -*-
"""Configurações centrais da aplicação MedDiag Web."""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # diretório backend/
load_dotenv(BASE_DIR / ".env")

APP_DIR = Path(__file__).resolve().parent

# --- Banco de dados ---
DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{BASE_DIR / 'meddiag.db'}")

# --- Autenticação JWT ---
# Em produção, defina a variável de ambiente JWT_SECRET_KEY com um valor
# aleatório e seguro (ex: openssl rand -hex 32). O valor abaixo é apenas
# um fallback para desenvolvimento local.
JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-secret-key-troque-em-producao-0123456789")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 dias

# --- Base de sintomas/doenças ---
SINTOMAS_JSON_PATH = APP_DIR / "Sintomas.json"

# --- Diagnóstico ---
PORCENTAGEM_MINIMA = 5.0
LIMITE_RESULTADOS = 15

# --- CORS ---
CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")

# --- Recuperação de senha ---
# Tempo de validade do token de redefinição de senha, em minutos.
RESET_TOKEN_EXPIRE_MINUTES = int(os.environ.get("RESET_TOKEN_EXPIRE_MINUTES", "30"))

# URL base do frontend, usada para montar o link enviado por e-mail
# (ex: https://app.meudominio.com/redefinir-senha?token=...).
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5173")

# --- Envio de e-mail (SMTP) ---
# Se SMTP_HOST não estiver configurado, os e-mails são apenas registrados
# no log da aplicação (modo desenvolvimento), nunca falhando silenciosamente
# nem bloqueando o fluxo do usuário.
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "true").lower() == "true"
EMAIL_FROM = os.environ.get("EMAIL_FROM", "MedDiag <nao-responda@meddiag.local>")

# --- Confirmação de e-mail ---
# Tempo de validade do link de confirmação de cadastro, em horas.
EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS = int(os.environ.get("EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS", "24"))

# Intervalo mínimo entre reenvios de confirmação, em segundos — evita que
# o endpoint de reenvio seja usado para inundar a caixa de entrada de
# alguém (proteção contra abuso/spam, mesmo sem rate limiting global).
EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS = int(
    os.environ.get("EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", "60")
)

# --- Rate limiting e proteção contra força bruta (login) ---
# Janela de tempo (em horas) considerada ao contar falhas recentes de
# login. Falhas mais antigas que isso não contam mais para o bloqueio.
LOGIN_BRUTE_FORCE_JANELA_HORAS = int(os.environ.get("LOGIN_BRUTE_FORCE_JANELA_HORAS", "24"))

# Limites genéricos (por IP) aplicados via SlowAPI — camada adicional de
# defesa contra flood de requisições, independente do bloqueio
# progressivo por credencial abaixo.
RATE_LIMIT_LOGIN = os.environ.get("RATE_LIMIT_LOGIN", "10/minute")
RATE_LIMIT_REGISTRAR = os.environ.get("RATE_LIMIT_REGISTRAR", "5/minute")
RATE_LIMIT_ESQUECI_SENHA = os.environ.get("RATE_LIMIT_ESQUECI_SENHA", "5/minute")
RATE_LIMIT_REENVIAR_CONFIRMACAO = os.environ.get("RATE_LIMIT_REENVIAR_CONFIRMACAO", "5/minute")
RATE_LIMIT_TOKEN_ENDPOINTS = os.environ.get("RATE_LIMIT_TOKEN_ENDPOINTS", "10/minute")

# --- Criptografia de dados sensíveis em repouso ---
# Chave(s) Fernet usada(s) para criptografar campos sensíveis do paciente
# (CPF, RG, telefone, endereço, observações clínicas, etc.) antes de
# gravar no banco. Gere uma chave de produção com:
#     python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
#
# Suporta ROTAÇÃO DE CHAVE: aceita múltiplas chaves separadas por vírgula.
# A PRIMEIRA da lista é usada para criptografar dados novos; TODAS são
# tentadas ao descriptografar (permite trocar a chave sem invalidar dados
# já gravados — basta manter a chave antiga na lista até re-gravar tudo).
#
# O valor abaixo é apenas um fallback de DESENVOLVIMENTO — troque em
# produção, e nunca reaproveite a mesma chave entre ambientes.
ENCRYPTION_KEY = os.environ.get(
    "ENCRYPTION_KEY", "sOZuBgriuJiyhbs6kyx82V9VCjtGpyrohqgDwwq9giY="
)

# --- Backups automáticos ---
# Diretório onde os arquivos de backup são gravados (criado automaticamente
# se não existir). Por padrão, uma pasta "backups" dentro do backend/.
BACKUP_DIR = os.environ.get("BACKUP_DIR", str(BASE_DIR / "backups"))

# Quantos backups de cada tipo manter (os mais antigos além disso são
# apagados automaticamente a cada novo backup do mesmo tipo). Backups
# manuais têm uma retenção maior por padrão, já que costumam ser feitos
# antes de uma operação arriscada (ex: uma migration) e vale a pena
# guardar por mais tempo.
BACKUP_RETENCAO_DIARIO = int(os.environ.get("BACKUP_RETENCAO_DIARIO", "7"))
BACKUP_RETENCAO_SEMANAL = int(os.environ.get("BACKUP_RETENCAO_SEMANAL", "4"))
BACKUP_RETENCAO_MANUAL = int(os.environ.get("BACKUP_RETENCAO_MANUAL", "10"))

# Agendador em processo (APScheduler) — opcional. Se você preferir usar
# cron do sistema operacional chamando `python scripts/run_backup.py`,
# deixe BACKUP_SCHEDULER_ENABLED=false (padrão) para não rodar os dois
# ao mesmo tempo.
BACKUP_SCHEDULER_ENABLED = os.environ.get("BACKUP_SCHEDULER_ENABLED", "false").lower() == "true"
BACKUP_HORARIO_DIARIO = os.environ.get("BACKUP_HORARIO_DIARIO", "02:00")  # HH:MM, hora do servidor
BACKUP_DIA_SEMANAL = os.environ.get("BACKUP_DIA_SEMANAL", "sun")  # mon,tue,wed,thu,fri,sat,sun
