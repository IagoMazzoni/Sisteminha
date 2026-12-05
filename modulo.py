"""Contrato de um módulo (aba) do Sisteminha.

Para criar um módulo novo basta:
  1. criar um pacote em `sisteminha/<nome>/` com rotas, serviço e repositório;
  2. expor nele uma constante `MODULO = Modulo(...)`;
  3. adicionar `<nome>.MODULO` à lista em `sisteminha/registro.py`.
Nenhum código dos outros módulos precisa mudar (RF-SYS02).
"""
from dataclasses import dataclass
from typing import Callable

from flask import Flask


@dataclass(frozen=True)
class Modulo:
    chave: str                      # igual ao nome do blueprint
    rotulo: str                     # texto da aba no menu
    descricao: str                  # texto do cartão na tela inicial
    endpoint_inicial: str           # endpoint aberto ao clicar na aba
    registrar: Callable[[Flask], None]  # registra blueprint e prepara o que precisar
