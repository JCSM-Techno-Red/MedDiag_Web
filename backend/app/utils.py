# -*- coding: utf-8 -*-
"""Funções utilitárias (portadas do utils.py da versão desktop)."""
import unicodedata
from datetime import datetime


def calcular_idade(data_nascimento: str) -> int:
    """Calcula a idade em anos a partir de uma data de nascimento em texto.
    Aceita os formatos DD/MM/AAAA, AAAA-MM-DD, DD-MM-AAAA, AAAAMMDD."""
    if not data_nascimento:
        return 0
    formatos = ["%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y%m%d"]
    for fmt in formatos:
        try:
            nasc = datetime.strptime(data_nascimento.strip(), fmt)
            hoje = datetime.now()
            idade = hoje.year - nasc.year
            if (hoje.month, hoje.day) < (nasc.month, nasc.day):
                idade -= 1
            return idade
        except ValueError:
            continue
    return 0


def nome_arquivo_seguro(texto: str, extensao: str = "pdf") -> str:
    """Converte um texto (ex: nome do paciente) em um nome de arquivo seguro
    para o header HTTP Content-Disposition, removendo acentuação. Necessário
    porque nomes de pacientes em português (ex: 'João', 'Cardíaco') geram
    bytes fora do intervalo latin-1, quebrando o download do PDF."""
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode("ascii")
    limpo = "".join(c if c.isalnum() else "_" for c in sem_acento).strip("_")
    limpo = "_".join(filter(None, limpo.split("_"))) or "arquivo"
    return f"{limpo}.{extensao}"
