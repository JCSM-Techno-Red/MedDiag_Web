# -*- coding: utf-8 -*-
"""Script manual para testar o envio REAL de e-mail com as credenciais SMTP
configuradas no .env, sem precisar passar pelo fluxo de cadastro/login.

Uso:
    cd backend
    python scripts/test_email.py destinatario@exemplo.com

Se SMTP_HOST estiver vazio no .env, o e-mail só será logado no console
(modo desenvolvimento) — configure o .env com um provedor real (ex: Brevo)
para testar o envio de verdade.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import SMTP_HOST, SMTP_USER, EMAIL_FROM  # noqa: E402
from app.email_utils import enviar_email  # noqa: E402


def main():
    if len(sys.argv) != 2:
        print("Uso: python scripts/test_email.py destinatario@exemplo.com")
        sys.exit(1)

    destinatario = sys.argv[1]

    print(f"SMTP_HOST configurado: {SMTP_HOST or '(vazio — modo dev/log)'}")
    print(f"SMTP_USER: {SMTP_USER or '(vazio)'}")
    print(f"EMAIL_FROM: {EMAIL_FROM}")
    print(f"Enviando e-mail de teste para: {destinatario}\n")

    sucesso = enviar_email(
        destinatario=destinatario,
        assunto="MedDiag — E-mail de teste",
        corpo_texto=(
            "Este é um e-mail de teste do MedDiag.\n\n"
            "Se você recebeu esta mensagem na sua caixa de entrada (e não "
            "apenas no log do servidor), a configuração de SMTP está "
            "funcionando corretamente."
        ),
        corpo_html=(
            "<div style='font-family:Arial,sans-serif'>"
            "<h2>MedDiag — E-mail de teste</h2>"
            "<p>Se você recebeu esta mensagem na sua caixa de entrada "
            "(e não apenas no log do servidor), a configuração de SMTP "
            "está funcionando corretamente.</p></div>"
        ),
    )

    if sucesso:
        print("✅ Envio concluído sem erro (verifique a caixa de entrada e o spam).")
    else:
        print("❌ Falha no envio — verifique as credenciais SMTP no .env e os logs acima.")


if __name__ == "__main__":
    main()
