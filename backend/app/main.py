# -*- coding: utf-8 -*-
"""Ponto de entrada da API MedDiag Web."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.config import CORS_ORIGINS
from app.rate_limit import limiter
from app.routers import auth, pacientes, diagnostico, catalogo, auditoria
from app.scheduler import iniciar_scheduler_backup, parar_scheduler_backup

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("meddiag")

# O schema do banco agora é gerenciado exclusivamente pelo Alembic
# (pasta migrations/), não mais por Base.metadata.create_all().
# Antes de subir a aplicação (primeira vez ou após atualizar o código),
# rode:
#     cd backend && alembic upgrade head


@asynccontextmanager
async def _ciclo_de_vida(app: FastAPI):
    # Startup: agendador interno de backup (só faz algo se
    # BACKUP_SCHEDULER_ENABLED=true).
    iniciar_scheduler_backup()
    yield
    # Shutdown
    parar_scheduler_backup()


app = FastAPI(
    title="MedDiag API",
    description="API de auxílio a diagnóstico médico baseado em sintomas, com gestão de pacientes multiusuário.",
    version="1.0.0",
    lifespan=_ciclo_de_vida,
)

# Rate limiting (SlowAPI) — necessário registrar o limiter no app.state e
# um exception handler para RateLimitExceeded, que já monta os headers
# HTTP corretos (Retry-After etc.) na resposta 429.
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
def _handler_rate_limit_excedido(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """Handler próprio para o 429 do SlowAPI.

    Usamos um handler customizado em vez de slowapi._rate_limit_exceeded_handler
    porque a injeção automática de headers do SlowAPI (headers_enabled=True)
    exige um pipeline totalmente assíncrono; nossos endpoints são síncronos
    (função `def`, não `async def`), o que quebra essa injeção. Aqui
    montamos o header Retry-After manualmente a partir da janela do limite
    que foi violado — mais simples e sem esse acoplamento.
    """
    janela_segundos = exc.limit.limit.get_expiry()
    return JSONResponse(
        status_code=429,
        content={"detail": f"Muitas requisições. Tente novamente em {janela_segundos} segundos."},
        headers={"Retry-After": str(janela_segundos)},
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(pacientes.router)
app.include_router(diagnostico.router)
app.include_router(catalogo.router)
app.include_router(auditoria.router)


@app.get("/", tags=["Status"])
def status_raiz():
    return {"status": "ok", "servico": "MedDiag API"}


@app.get("/health", tags=["Status"])
def health_check():
    return {"status": "healthy"}
