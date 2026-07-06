#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Executa ou restaura um backup do banco de dados do MedDiag.

Uso (a partir da pasta backend/, com o ambiente virtual ativado):

    python scripts/run_backup.py --tipo manual
    python scripts/run_backup.py --tipo diario     # chamado pelo cron/scheduler
    python scripts/run_backup.py --tipo semanal    # chamado pelo cron/scheduler
    python scripts/run_backup.py --restaurar backups/meddiag_backup_manual_20260101_020000.sqlite.gz

Exemplo de crontab (rodando diariamente às 2h e semanalmente aos domingos às 3h):

    0 2 * * *   cd /caminho/para/backend && /caminho/para/venv/bin/python scripts/run_backup.py --tipo diario   >> logs/backup.log 2>&1
    0 3 * * sun cd /caminho/para/backend && /caminho/para/venv/bin/python scripts/run_backup.py --tipo semanal  >> logs/backup.log 2>&1

A restauração é uma operação DESTRUTIVA — rode com a aplicação parada e
confirme o caminho do arquivo com cuidado. Uma cópia de segurança do
banco atual é criada automaticamente antes de sobrescrever (ver
app.backup.restaurar_backup).
"""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.backup import criar_backup, restaurar_backup, TIPOS_VALIDOS  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


def main() -> int:
    parser = argparse.ArgumentParser(description="Backup e restauração do banco MedDiag.")
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--tipo", choices=TIPOS_VALIDOS, help="Cria um novo backup deste tipo.")
    grupo.add_argument("--restaurar", metavar="ARQUIVO.gz", help="Restaura o banco a partir de um backup existente.")
    args = parser.parse_args()

    if args.tipo:
        resultado = criar_backup(args.tipo)
        if not resultado.sucesso:
            print(f"FALHA: {resultado.mensagem}", file=sys.stderr)
            return 1
        print(f"OK: backup criado em {resultado.caminho} ({resultado.tamanho_bytes} bytes, {resultado.duracao_ms}ms)")
        return 0

    resposta = input(
        f"Isso vai SUBSTITUIR o banco de dados atual pelo conteúdo de "
        f"'{args.restaurar}'. Digite 'CONFIRMO' para prosseguir: "
    )
    if resposta.strip() != "CONFIRMO":
        print("Restauração cancelada.")
        return 1

    try:
        restaurar_backup(args.restaurar)
    except Exception as exc:  # noqa: BLE001
        print(f"FALHA na restauração: {exc}", file=sys.stderr)
        return 1

    print("OK: banco restaurado com sucesso.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
