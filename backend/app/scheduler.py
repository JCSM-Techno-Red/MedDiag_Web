# -*- coding: utf-8 -*-
"""Agendador interno (opcional) de backups diários/semanais, usando
APScheduler dentro do próprio processo da aplicação.

Só é ativado se BACKUP_SCHEDULER_ENABLED=true no .env. Se você preferir
usar o cron do sistema operacional (mais robusto para produção — não
depende do processo da API estar de pé, sobrevive a restarts do
container, etc.), deixe desativado e configure crontab para chamar:

    */0 2 * * *  cd /caminho/backend && python scripts/run_backup.py --tipo diario
    0 3 * * sun  cd /caminho/backend && python scripts/run_backup.py --tipo semanal

O agendador interno existe para quem quer algo "funcionando de fábrica"
sem configurar cron externo (ex: um único servidor pequeno, ambiente de
homologação, ou Windows sem cron nativo).
"""
import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.backup import criar_backup
from app.config import BACKUP_SCHEDULER_ENABLED, BACKUP_HORARIO_DIARIO, BACKUP_DIA_SEMANAL

logger = logging.getLogger("meddiag.scheduler")

_scheduler: "BackgroundScheduler | None" = None


def _job_backup_diario() -> None:
    logger.info("Executando backup diário agendado...")
    criar_backup("diario")


def _job_backup_semanal() -> None:
    logger.info("Executando backup semanal agendado...")
    criar_backup("semanal")


def iniciar_scheduler_backup() -> None:
    """Inicia o agendador em background, se habilitado via config.
    Chamado uma vez no startup da aplicação (ver app/main.py)."""
    global _scheduler
    if not BACKUP_SCHEDULER_ENABLED:
        logger.info("Agendador interno de backup DESATIVADO (BACKUP_SCHEDULER_ENABLED=false).")
        return

    hora, minuto = BACKUP_HORARIO_DIARIO.split(":")
    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(
        _job_backup_diario, CronTrigger(hour=int(hora), minute=int(minuto)),
        id="backup_diario", replace_existing=True,
    )
    _scheduler.add_job(
        _job_backup_semanal, CronTrigger(day_of_week=BACKUP_DIA_SEMANAL, hour=int(hora), minute=int(minuto)),
        id="backup_semanal", replace_existing=True,
    )
    _scheduler.start()
    logger.info(
        "Agendador interno de backup ATIVADO: diário às %s UTC, semanal %s às %s UTC.",
        BACKUP_HORARIO_DIARIO, BACKUP_DIA_SEMANAL, BACKUP_HORARIO_DIARIO,
    )


def parar_scheduler_backup() -> None:
    """Encerra o agendador de forma limpa (chamado no shutdown da aplicação)."""
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
