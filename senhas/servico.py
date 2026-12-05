"""Regras do módulo Senhas: validação, busca por similaridade e agrupamento."""
import sqlite3

from ..erros import NaoEncontradoErro, ValidacaoErro
from . import repositorio as repo
from .indice_trigramas import IndiceTrigramas, normalizar


def construir_indice(conn: sqlite3.Connection) -> IndiceTrigramas:
    """Monta o índice em memória a partir do que está no banco."""
    indice = IndiceTrigramas()
    for linha in repo.listar(conn):
        indice.adicionar(linha["id"], linha["servico"])
    return indice


class ServicoSenhas:
    def __init__(self, conn: sqlite3.Connection, indice: IndiceTrigramas) -> None:
        self.conn = conn
        self.indice = indice

    # ------------------------------------------------------------ consulta
    def obter(self, id_: int) -> sqlite3.Row:
        credencial = repo.obter(self.conn, id_)
        if credencial is None:
            raise NaoEncontradoErro("Credencial não encontrada.")
        return credencial

    def listar(self, termo: str = "") -> list[sqlite3.Row]:
        """Sem termo: todas, em ordem alfabética. Com termo: as parecidas, da mais relevante à menos."""
        termo = (termo or "").strip()
        if not termo:
            return repo.listar(self.conn)

        achados = self.indice.buscar(termo)
        posicao = {id_: pos for pos, (id_, _pontuacao) in enumerate(achados)}
        linhas = repo.listar_por_ids(self.conn, list(posicao))
        return sorted(linhas, key=lambda linha: posicao[linha["id"]])

    @staticmethod
    def agrupar_por_servico(credenciais: list[sqlite3.Row]) -> list[tuple[str, list[sqlite3.Row]]]:
        """Junta credenciais do mesmo serviço, ignorando caixa, acentos e pontuação
        ("Gmail", "gmail " e "GMAIL" viram um grupo). Preserva a ordem recebida."""
        grupos: dict[str, list[sqlite3.Row]] = {}
        nomes: dict[str, str] = {}
        for credencial in credenciais:
            chave = normalizar(credencial["servico"]) or credencial["servico"].casefold()
            grupos.setdefault(chave, []).append(credencial)
            nomes.setdefault(chave, credencial["servico"])
        return [(nomes[chave], itens) for chave, itens in grupos.items()]

    # ------------------------------------------------------------ comandos
    def criar(self, servico: str, login: str, senha: str, observacoes: str = "") -> int:
        servico, login, senha, observacoes = self._validar(servico, login, senha, observacoes)
        with self.conn:
            novo_id = repo.inserir(self.conn, servico, login, senha, observacoes)
        self.indice.adicionar(novo_id, servico)
        return novo_id

    def atualizar(self, id_: int, servico: str, login: str, senha: str, observacoes: str = "") -> None:
        self.obter(id_)
        servico, login, senha, observacoes = self._validar(servico, login, senha, observacoes)
        with self.conn:
            repo.atualizar(self.conn, id_, servico, login, senha, observacoes)
        self.indice.adicionar(id_, servico)   # reindexa com o nome novo

    def excluir(self, id_: int) -> None:
        self.obter(id_)
        with self.conn:
            repo.excluir(self.conn, id_)
        self.indice.remover(id_)

    # ------------------------------------------------------------ privado
    @staticmethod
    def _validar(servico: str, login: str, senha: str, observacoes: str) -> tuple[str, str, str, str]:
        servico = (servico or "").strip()
        login = (login or "").strip()
        observacoes = (observacoes or "").strip()
        senha = senha or ""
        if not senha.strip():              # só espaços = esquecimento; normaliza para "sem senha"
            senha = ""                     # (espaços no meio/fim de uma senha real são preservados)
        if not servico:
            raise ValidacaoErro("Informe o serviço ou site.")
        if not login and not senha:        # apps que pedem só senha ou só login são válidos
            raise ValidacaoErro("Informe o login, a senha, ou os dois.")
        return servico, login, senha, observacoes
