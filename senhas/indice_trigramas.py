"""Índice invertido de trigramas para busca por similaridade (RF-S05, RF-S06).

Ideia
-----
Cada texto é quebrado em trigramas de caracteres (como o `pg_trgm` do PostgreSQL):
"gmail" -> {"  g", " gm", "gma", "mai", "ail", "il "}. O índice guarda, para cada
trigrama, o conjunto de ids de documentos que o contêm:

    "gma" -> {1, 7}      "mai" -> {1, 7, 12}      ...

Na busca, só os documentos que compartilham ao menos um trigrama com o termo
são visitados (em vez de comparar com todos), e cada um recebe uma pontuação:

    cobertura = |Q ∩ D| / |Q|              (quanto do termo aparece no documento)
    dice      = 2|Q ∩ D| / (|Q| + |D|)     (quão parecidos são os dois conjuntos)
    pontuação = 0,7 · cobertura + 0,3 · dice

A cobertura faz "gmail" achar "Google Gmail Trabalho" (o termo está contido);
o Dice desempata a favor de nomes mais curtos/próximos ("Gmail" > "Gmail Trabalho").

Complexidade: inserir/remover O(|trigramas do texto|); buscar O(soma dos tamanhos
das listas dos trigramas do termo). Nada aqui conhece Flask ou SQLite — o índice
vive em memória e é reconstruído a partir do banco quando o sistema sobe.
"""
from __future__ import annotations

import re
import threading
import unicodedata
from collections import defaultdict

PESO_COBERTURA = 0.7
PESO_DICE = 0.3
LIMIAR_PADRAO = 0.3


def normalizar(texto: str) -> str:
    """Minúsculas, sem acentos, só letras/dígitos separados por um espaço."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", sem_acento.casefold()).strip()


def trigramas(texto: str) -> frozenset[str]:
    """Trigramas de cada palavra, com preenchimento (2 espaços antes, 1 depois)."""
    resultado: set[str] = set()
    for palavra in normalizar(texto).split():
        preenchida = f"  {palavra} "
        resultado.update(preenchida[i:i + 3] for i in range(len(preenchida) - 2))
    return frozenset(resultado)


class IndiceTrigramas:
    """Mapeia id -> texto indexado, com busca ordenada por similaridade."""

    def __init__(self) -> None:
        self._invertido: dict[str, set[int]] = defaultdict(set)
        self._por_id: dict[int, frozenset[str]] = {}
        self._trava = threading.RLock()   # o servidor de desenvolvimento do Flask usa threads

    def __len__(self) -> int:
        return len(self._por_id)

    def adicionar(self, id_: int, texto: str) -> None:
        """Indexa (ou reindexa, se o id já existir) um texto."""
        with self._trava:
            self.remover(id_)
            tris = trigramas(texto)
            self._por_id[id_] = tris
            for tri in tris:
                self._invertido[tri].add(id_)

    def remover(self, id_: int) -> None:
        with self._trava:
            tris = self._por_id.pop(id_, None)
            if tris is None:
                return
            for tri in tris:
                ids = self._invertido[tri]
                ids.discard(id_)
                if not ids:
                    del self._invertido[tri]

    def buscar(self, termo: str, limiar: float = LIMIAR_PADRAO) -> list[tuple[int, float]]:
        """Devolve [(id, pontuação)] da mais para a menos parecida (pontuação ≥ limiar)."""
        consulta = trigramas(termo)
        if not consulta:
            return []

        with self._trava:
            em_comum: dict[int, int] = defaultdict(int)
            for tri in consulta:
                for id_ in self._invertido.get(tri, ()):
                    em_comum[id_] += 1

            resultados = []
            for id_, qtd in em_comum.items():
                cobertura = qtd / len(consulta)
                dice = 2 * qtd / (len(consulta) + len(self._por_id[id_]))
                pontuacao = PESO_COBERTURA * cobertura + PESO_DICE * dice
                if pontuacao >= limiar:
                    resultados.append((id_, pontuacao))

        resultados.sort(key=lambda par: (-par[1], par[0]))
        return resultados
