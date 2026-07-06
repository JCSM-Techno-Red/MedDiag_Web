# -*- coding: utf-8 -*-
"""Fixtures compartilhadas dos testes: banco SQLite isolado (arquivo
temporário por sessão de teste) e TestClient do FastAPI."""
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key")
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_meddiag.db")

from app.database import Base, get_db  # noqa: E402
from app import models  # noqa: E402,F401
from app.main import app  # noqa: E402


TEST_DB_PATH = Path(__file__).resolve().parent.parent / "test_meddiag.db"
engine = create_engine(f"sqlite:///{TEST_DB_PATH}", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _override_get_db


@pytest.fixture(scope="session", autouse=True)
def _preparar_banco():
    """Cria o schema uma vez para toda a sessão de testes e remove o
    arquivo de banco ao final."""
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


@pytest.fixture()
def db_session():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def _isolar_rate_limit_e_login_attempts():
    """Isolamento entre testes para as features de rate limiting:

    1) Reseta o storage em memória do SlowAPI antes de cada teste — senão
       requisições de um teste "gastam" a cota de outro (TestClient usa
       sempre o mesmo IP fake, então sem isso os testes se atrapalhariam).
    2) Limpa a tabela login_attempts ao final de cada teste, pelo mesmo
       motivo: o bloqueio progressivo é contado por IP, e todos os testes
       compartilham o mesmo banco de dados da sessão.
    """
    if hasattr(app.state, "limiter"):
        app.state.limiter.reset()
    yield
    session = TestingSessionLocal()
    try:
        session.query(models.LoginAttempt).delete()
        session.commit()
    finally:
        session.close()
