# -*- coding: utf-8 -*-
"""Rate limiting genérico por IP (SlowAPI), aplicado como camada adicional
de defesa nos endpoints de autenticação — independente do bloqueio
progressivo por credencial em app.brute_force, que é mais inteligente
(considera identidade, não só volume bruto de requisições).

Por que as duas camadas:
- SlowAPI: barato, protege contra flood de requisições em geral (inclusive
  contra e-mails inexistentes, tokens aleatórios, etc.), baseado só em IP.
- brute_force.py: mais preciso, com backoff progressivo real (5/10/15
  tentativas -> 5min/15min/1h) por e-mail, por IP e pela combinação.
"""
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
