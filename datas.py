"""Funções puras de calendário (sem acesso a banco nem a Flask)."""
import calendar
import re
from datetime import date

from .erros import ValidacaoErro

MESES = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)
_PADRAO_MES = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def mes_de(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def validar_mes(texto: str | None) -> str:
    """Garante o formato AAAA-MM e devolve o texto limpo."""
    correspondencia = _PADRAO_MES.match((texto or "").strip())
    if not correspondencia:
        raise ValidacaoErro("Mês inválido: use o formato AAAA-MM.")
    return correspondencia.group(0)


def _ano_e_mes(mes: str) -> tuple[int, int]:
    ano, numero = validar_mes(mes).split("-")
    return int(ano), int(numero)


def deslocar_mes(mes: str, quantidade: int) -> str:
    ano, numero = _ano_e_mes(mes)
    ano_novo, indice = divmod(ano * 12 + (numero - 1) + quantidade, 12)
    return f"{ano_novo:04d}-{indice + 1:02d}"


def indice_mes(mes: str) -> int:
    """Número de meses desde o ano 0: permite comparar e subtrair meses com aritmética simples."""
    ano, numero = _ano_e_mes(mes)
    return ano * 12 + (numero - 1)


def parcela_do_mes(mes_inicio: str, total: int | None, mes: str) -> int | None:
    """Número (1..total) da parcela que cai em `mes` para algo que começa em `mes_inicio`
    e dura `total` meses; None se `mes` está antes do início ou depois do fim."""
    if not total:
        return None
    numero = indice_mes(mes) - indice_mes(mes_inicio) + 1
    return numero if 1 <= numero <= total else None


def mes_final(mes_inicio: str, total: int) -> str:
    """Último mês de algo que começa em `mes_inicio` e dura `total` meses."""
    return deslocar_mes(mes_inicio, total - 1)


def limites_do_mes(mes: str) -> tuple[str, str]:
    """('2026-02-01', '2026-02-28') — útil para filtros BETWEEN em texto ISO."""
    ano, numero = _ano_e_mes(mes)
    ultimo = calendar.monthrange(ano, numero)[1]
    return f"{mes}-01", f"{mes}-{ultimo:02d}"


def rotulo_mes(mes: str) -> str:
    ano, numero = _ano_e_mes(mes)
    return f"{MESES[numero - 1].capitalize()} de {ano}"


def dia_no_mes(mes: str, dia: int) -> date:
    """Dia `dia` do mês, limitado ao último dia (vencimento 31 em fevereiro -> 28/29)."""
    ano, numero = _ano_e_mes(mes)
    return date(ano, numero, min(dia, calendar.monthrange(ano, numero)[1]))


def adicionar_meses(d: date, quantidade: int) -> date:
    """Soma meses mantendo o dia, limitado ao último dia do mês de destino."""
    ano, indice = divmod(d.year * 12 + (d.month - 1) + quantidade, 12)
    mes = indice + 1
    return date(ano, mes, min(d.day, calendar.monthrange(ano, mes)[1]))


def parse_data(texto: str | None) -> date:
    try:
        return date.fromisoformat((texto or "").strip())
    except ValueError:
        raise ValidacaoErro("Data inválida.") from None


def data_br(valor: date | str | None) -> str:
    """Filtro Jinja: aceita date ou texto ISO e devolve dd/mm/aaaa."""
    if not valor:
        return ""
    if isinstance(valor, str):
        valor = date.fromisoformat(valor)
    return valor.strftime("%d/%m/%Y")


def mes_br(mes: str | None) -> str:
    """Filtro Jinja: '2026-03' -> '03/2026'."""
    return f"{mes[5:7]}/{mes[:4]}" if mes else ""
