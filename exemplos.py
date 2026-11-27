"""Casos reais da auditoria de páginas de vendas (textos copiados em 27/11/2026)."""

from pathlib import Path

PASTA = Path(__file__).parent / "exemplos"

EXEMPLOS = {
    "Facial Academy — Black Vitalícia": {
        "arquivo": "facial_academy.txt",
        "config": {
            "tipo_cobranca": "compra_unica",
            "prazo_meses": None,
            "renova_automaticamente": False,
            "preco_a_vista": 5997.00,
            "parcelas": 12,
            "valor_parcela": 588.89,
        },
        "nota": "Configuração suposta a partir da página: o checkout ficou atrás de um formulário de dados.",
    },
    "Pilates Club": {
        "arquivo": "pilates_club.txt",
        "config": {
            "tipo_cobranca": "compra_unica",
            "prazo_meses": 12,
            "renova_automaticamente": False,
            "preco_a_vista": 297.00,
            "parcelas": 12,
            "valor_parcela": 30.72,
        },
        "nota": "Configuração do checkout (Kiwify): compra única de 12 meses.",
    },
    "Super Combo Vitalício": {
        "arquivo": "super_combo.txt",
        "config": {
            "tipo_cobranca": "compra_unica",
            "prazo_meses": None,
            "renova_automaticamente": False,
            "preco_a_vista": 997.00,
            "parcelas": 12,
            "valor_parcela": 109.27,
        },
        "nota": "Configuração do checkout (Hotmart): compra única.",
    },
    "Sobremesas na Travessa": {
        "arquivo": "sobremesas_na_travessa.txt",
        "config": {
            "tipo_cobranca": "compra_unica",
            "prazo_meses": 12,
            "renova_automaticamente": False,
            "preco_a_vista": 197.00,
            "parcelas": 12,
            "valor_parcela": 21.59,
        },
        "nota": "Configuração do checkout (Hotmart): compra única, 1 ano de acesso.",
    },
    # Teste de generalização: esta página NÃO foi usada para ajustar os prompts.
    "Lycurgo Vitalícia": {
        "arquivo": "lycurgo_vitalicia.txt",
        "config": {
            "tipo_cobranca": "compra_unica",
            "prazo_meses": None,
            "renova_automaticamente": False,
            "preco_a_vista": 997.00,
            "parcelas": 12,
            "valor_parcela": 98.32,
        },
        "nota": "Caso novo, não usado nos ajustes dos prompts (teste de generalização). Compra única, vitalício.",
        "caso_novo": True,
    },
}


def ler_texto(nome: str) -> str:
    return (PASTA / EXEMPLOS[nome]["arquivo"]).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Rodadas salvas da v4 (modo demonstração)
# ---------------------------------------------------------------------------
# Conferência ESTRITA, feita à mão, de cada rodada salva (ver "Registro de avaliações" no CLAUDE.md).
# "categoria" agrupa rodadas com o mesmo resultado; "bateu" diz se a rodada bate com o gabarito
# no critério estrito (o alerta fala do problema certo), e não só na contagem do avaliar.py.
RODADAS = {
    "Facial Academy — Black Vitalícia": [
        {"categoria": "nenhuma das 2 contradições", "bateu": False},
        {"categoria": "só a contradição da renovação", "bateu": False},
        {"categoria": "as 2 contradições", "bateu": True},
        {"categoria": "só a contradição da renovação", "bateu": False},  # o grupo virou lacuna
    ],
    "Pilates Club": [
        {"categoria": "contradição + lacuna", "bateu": True},
        {"categoria": "contradição + lacuna", "bateu": True},
        {"categoria": "contradição + lacuna", "bateu": True},
        {"categoria": "contradição + lacuna + 1 contradição extra (plausível)", "bateu": True},
    ],
    "Super Combo Vitalício": [
        {"categoria": "só a lacuna leve do CF+ (tolerada)", "bateu": True},
        {"categoria": "nenhum alerta de prazo", "bateu": True},
        {"categoria": "só a lacuna leve do CF+ (tolerada)", "bateu": True},
        {"categoria": "nenhum alerta de prazo", "bateu": True},
    ],
    "Sobremesas na Travessa": [
        {"categoria": "só o aviso do total parcelado", "bateu": True},
    ] * 4,
    "Lycurgo Vitalícia": [
        {"categoria": "falso positivo de preço (aluno × não aluno)", "bateu": False},
        {"categoria": "só o aviso do total parcelado", "bateu": True},
    ],
}


def arquivo_rodada(nome: str, rodada: int) -> Path:
    """Caminho do JSON salvo de um exemplo numa rodada (1, 2, ...)."""
    ex = EXEMPLOS[nome]
    pasta = f"lycurgo_v4_41_r{rodada}" if ex.get("caso_novo") else f"v4_41_r{rodada}"
    return Path(__file__).parent / "resultados" / pasta / ex["arquivo"].replace(".txt", ".json")


def rodada_padrao(nome: str) -> int:
    """A rodada que mostra o resultado mais frequente do caso. Em empate, a de número menor."""
    rodadas = RODADAS[nome]
    freq = {}
    for r in rodadas:
        freq[r["categoria"]] = freq.get(r["categoria"], 0) + 1
    maior = max(freq.values())
    return min(i for i, r in enumerate(rodadas, 1) if freq[r["categoria"]] == maior)


def acertos(nome: str) -> tuple[int, int]:
    """(rodadas que bateram com o gabarito no critério estrito, total de rodadas)."""
    rodadas = RODADAS[nome]
    return sum(r["bateu"] for r in rodadas), len(rodadas)
