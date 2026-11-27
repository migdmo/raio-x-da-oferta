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
