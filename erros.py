"""Erros de domínio, independentes de Flask e de SQLite.

As camadas de serviço levantam estes erros; a camada de rotas decide como
apresentá-los (mensagem no formulário, página 404 etc.).
"""


class ErroDeDominio(Exception):
    """Base para erros esperados, que podem ser mostrados ao usuário."""


class ValidacaoErro(ErroDeDominio):
    """Dado informado pelo usuário é inválido ou viola uma regra de negócio."""


class NaoEncontradoErro(ErroDeDominio):
    """O registro pedido não existe."""
