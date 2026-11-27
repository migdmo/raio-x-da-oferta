"""Roda os 4 exemplos reais com a OpenAI e compara com o gabarito.

Uso:  python avaliar.py
      MODELO_RACIOCINIO=gpt-4.1-mini python avaliar.py   (troca o modelo da etapa de raciocínio; padrão: gpt-4.1)
      PASTA_RESULTADOS=resultados/rodada1 python avaliar.py
      CASOS=novos python avaliar.py        (só os casos novos, não usados nos ajustes)
      CASOS=todos python avaliar.py        (todos)   |   CASOS=lycurgo,pilates (parte do nome)
      Sem CASOS: roda os 4 casos usados nos ajustes dos prompts.
Precisa da chave no .env (OPENAI_API_KEY). Salva cada resultado em resultados/<exemplo>.json
(ou na pasta indicada) e mostra os tokens gastos e o custo aproximado.
"""

import json
import os
from dataclasses import asdict
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.callbacks import get_usage_metadata_callback

from exemplos import EXEMPLOS, ler_texto
from raio_x import ConfigOferta, analisar, criar_analisador

# Critérios mínimos do gabarito (ver CLAUDE.md). "contradicao" conta alertas da IA e das regras.
GABARITO = {
    "Facial Academy — Black Vitalícia": {
        "descricao": "2 contradições: 'sem renovação' × FAQ de renovação automática; grupo de 1 ano somado nos anos 2 e 3",
        "ok": lambda c: c["contradicao"] >= 2,
    },
    "Pilates Club": {
        "descricao": "1 contradição ('assinatura mensal' × 'sem mensalidade/anual de valor único') e 1 lacuna (fim dos 12 meses)",
        "ok": lambda c: c["contradicao"] >= 1 and c["lacuna"] >= 1,
    },
    "Super Combo Vitalício": {
        "descricao": "sem contradição (o FAQ esclarece que o CF+ tem 12 meses); aviso leve tolerado",
        "ok": lambda c: c["contradicao"] == 0,
    },
    "Sobremesas na Travessa": {
        "descricao": "sem contradição e sem lacuna; só o aviso do total parcelado",
        "ok": lambda c: c["contradicao"] == 0 and c["lacuna"] == 0,
    },
    # Teste de generalização (página não usada nos ajustes).
    "Lycurgo Vitalícia": {
        "descricao": "sem contradição e sem lacuna de prazo (o FAQ define 'vitalício'); só o aviso do total parcelado",
        "ok": lambda c: c["contradicao"] == 0 and c["lacuna"] == 0,
    },
}


def escolher_casos(filtro: str) -> list[str]:
    """Sem filtro: os casos de ajuste. 'novos': só os casos novos. 'todos': tudo. Senão, partes do nome."""
    filtro = filtro.strip().lower()
    if not filtro:
        return [n for n, ex in EXEMPLOS.items() if not ex.get("caso_novo")]
    if filtro == "todos":
        return list(EXEMPLOS)
    if filtro == "novos":
        return [n for n, ex in EXEMPLOS.items() if ex.get("caso_novo")]
    partes = [p.strip() for p in filtro.split(",") if p.strip()]
    casos = [n for n in EXEMPLOS if any(p in n.lower() for p in partes)]
    if not casos:
        raise SystemExit(f"Nenhum caso corresponde a CASOS={filtro!r}. Casos: {', '.join(EXEMPLOS)}")
    return casos


# Preço da OpenAI em US$ por 1 milhão de tokens (entrada, entrada em cache, saída).
# Tabela de lançamento do GPT-4.1; confira em openai.com/api/pricing antes de citar na apresentação.
PRECOS = {
    "gpt-4.1-mini": (0.40, 0.10, 1.60),
    "gpt-4.1": (2.00, 0.50, 8.00),
}


def custo_usd(uso: dict) -> float:
    """Soma o custo de todas as chamadas, a partir do uso de tokens por modelo."""
    total = 0.0
    for modelo, u in uso.items():
        # o nome vem com data (ex.: gpt-4.1-mini-2025-04-14); testa o nome mais longo primeiro
        chave = next((k for k in sorted(PRECOS, key=len, reverse=True) if modelo.startswith(k)), None)
        if chave is None:
            print(f"   (sem preço cadastrado para {modelo})")
            continue
        entrada, cache, saida = PRECOS[chave]
        em_cache = (u.get("input_token_details") or {}).get("cache_read", 0)
        total += ((u["input_tokens"] - em_cache) * entrada + em_cache * cache + u["output_tokens"] * saida) / 1e6
    return total


def main():
    load_dotenv()
    chave = os.getenv("OPENAI_API_KEY")
    if not chave:
        raise SystemExit("Defina OPENAI_API_KEY no .env")

    modelo = os.getenv("MODELO", "gpt-4.1-mini")
    modelo_raciocinio = os.getenv("MODELO_RACIOCINIO", "gpt-4.1")
    coletor, raciocinador = criar_analisador(chave, modelo, modelo_raciocinio)
    print(f"Modelos: coleta={modelo}, raciocínio={modelo_raciocinio or modelo}")
    pasta = Path(os.getenv("PASTA_RESULTADOS", "resultados"))
    pasta.mkdir(parents=True, exist_ok=True)
    acertos = 0
    custo_total = 0.0
    casos = escolher_casos(os.getenv("CASOS", ""))

    for nome in casos:
        ex = EXEMPLOS[nome]
        texto = ler_texto(nome)
        if not texto.strip():
            raise SystemExit(f"O arquivo exemplos/{ex['arquivo']} está vazio.")
        with get_usage_metadata_callback() as uso:
            r = analisar(texto, ConfigOferta(**ex["config"]), coletor, raciocinador)
        custo = custo_usd(uso.usage_metadata)
        custo_total += custo
        contagem = {"contradicao": 0, "lacuna": 0, "informacao": 0}
        for a in r.alertas:
            contagem[a.tipo] += 1
        ok = GABARITO[nome]["ok"](contagem)
        acertos += ok

        print(f"\n{'✅' if ok else '❌'} {nome}")
        print(f"   esperado: {GABARITO[nome]['descricao']}")
        print(f"   obtido:   {contagem} | trechos verificados: {len(r.trechos)} | descartados: {len(r.citacoes_descartadas)}")
        tokens = {m: (u["input_tokens"], u["output_tokens"]) for m, u in uso.usage_metadata.items()}
        print(f"   tokens (entrada, saída): {tokens} | custo ≈ US$ {custo:.4f}")
        for a in r.alertas:
            print(f"   - [{a.tipo} / {a.origem}] {a.titulo}")

        arquivo = pasta / (ex["arquivo"].replace(".txt", ".json"))
        arquivo.write_text(json.dumps(asdict(r), ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nResultado: {acertos} de {len(casos)} casos de acordo com o gabarito.")
    print(f"Custo da rodada ≈ US$ {custo_total:.4f} (média por análise ≈ US$ {custo_total / len(casos):.4f})")


if __name__ == "__main__":
    main()
