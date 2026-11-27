"""Testes da parte que não depende da OpenAI: verificação de citações, regras e resumo.

As duas etapas de IA são substituídas por versões falsas que devolvem respostas prontas.
"""

from exemplos import EXEMPLOS, ler_texto
from raio_x import (
    AlertaIA,
    Coleta,
    ComponenteIA,
    ConfigOferta,
    Raciocinio,
    Trecho,
    analisar,
    citacao_existe,
    localizar,
    normalizar,
)


class Falso:
    """Substitui uma etapa de IA: devolve sempre a mesma resposta e guarda o que recebeu."""

    def __init__(self, resposta):
        self.resposta = resposta
        self.recebido = None

    def invoke(self, entrada):
        self.recebido = entrada
        return self.resposta.model_copy(deep=True)


def config(**kw):
    base = dict(tipo_cobranca="compra_unica", prazo_meses=None, renova_automaticamente=False,
                preco_a_vista=997.0, parcelas=12, valor_parcela=109.27)
    base.update(kw)
    return ConfigOferta(**base)


# --- Verificação de citações -------------------------------------------------

def test_citacao_literal_existe():
    pagina = normalizar(ler_texto("Facial Academy — Black Vitalícia"))
    assert citacao_existe("Pagamento único. Sem mensalidade, sem renovação, sem reajuste.", pagina)
    assert citacao_existe("depois disso, a renovação é automática", pagina)


def test_citacao_com_espacos_maiusculas_e_aspas():
    pagina = normalizar(ler_texto("Pilates Club"))
    assert citacao_existe('"o pilates club é uma   ASSINATURA MENSAL"', pagina)


def test_citacao_com_reticencias():
    pagina = normalizar(ler_texto("Pilates Club"))
    assert citacao_existe("O plano é anual [...] valor único de R$ 297,00", pagina)


def test_citacao_quase_igual_devolve_texto_real():
    pagina = normalizar(ler_texto("Super Combo Vitalício"))
    # a IA trocou o ponto final por vírgula e "Não." por "Não,"
    achado = localizar("Não, O CF+ é um benefício adicional com 12 meses de acesso", pagina)
    assert achado is not None and "12 meses de acesso" in achado


def test_citacao_inventada_e_descartada():
    pagina = normalizar(ler_texto("Sobremesas na Travessa"))
    assert not citacao_existe("Acesso vitalício com renovação automática garantida", pagina)
    assert not citacao_existe("1 ano", pagina)  # curto demais para valer como prova


# --- Fluxo completo com IA falsa ---------------------------------------------

def test_fluxo_facial_descarta_trecho_inventado_e_aplica_regras():
    texto = ler_texto("Facial Academy — Black Vitalícia")
    coleta = Coleta(trechos=[
        Trecho(citacao="Pagamento único. Sem mensalidade, sem renovação, sem reajuste.",
               componente="oferta inteira", assunto="renovacao"),
        Trecho(citacao="Na assinatura anual e Black, você permanece pelo período de 1 ano e, depois disso, "
                       "a renovação é automática.", componente="assinatura anual e Black", assunto="renovacao"),
        Trecho(citacao="1 ano de acesso ao grupo", componente="grupo de WhatsApp", assunto="prazo_de_acesso"),
        Trecho(citacao="Acesso garantido por 6 meses", componente="inventado", assunto="prazo_de_acesso"),
    ])
    raciocinio = Raciocinio(
        componentes=[
            ComponenteIA(nome="Facial Class Black Vitalícia", tipo="vitalicio", prazo=None,
                         renovacao="nao_renova", provas=[1]),
            ComponenteIA(nome="Grupo de suporte no WhatsApp", tipo="com_prazo", prazo="1 ano",
                         renovacao="nao_informado", provas=[3]),
            ComponenteIA(nome="Sem prova", tipo="com_prazo", prazo="6 meses",
                         renovacao="nao_informado", provas=[99]),
        ],
        alertas=[
            AlertaIA(tipo="contradicao", titulo="Sem renovação × renovação automática", explicacao="...",
                     provas=[1, 2]),
            AlertaIA(tipo="lacuna", titulo="Alerta sem prova", explicacao="...", provas=[]),
        ],
    )
    coletor, raciocinador = Falso(coleta), Falso(raciocinio)
    r = analisar(texto, config(preco_a_vista=5997.0, valor_parcela=588.89), coletor, raciocinador)

    assert r.citacoes_descartadas == ["Acesso garantido por 6 meses"]
    assert len(r.trechos) == 3
    # a segunda etapa só recebeu trechos verificados, numerados
    assert "[3]" in raciocinador.recebido["trechos"] and "[4]" not in raciocinador.recebido["trechos"]
    assert "compra única" in raciocinador.recebido["config"]

    assert [c.nome for c in r.componentes] == ["Facial Class Black Vitalícia", "Grupo de suporte no WhatsApp"]
    assert [a.titulo for a in r.alertas if a.origem == "IA"] == ["Sem renovação × renovação automática"]
    assert r.alertas[0].tipo == "contradicao"
    assert any(a.tipo == "informacao" and "R$ 7.066,68" in a.titulo for a in r.alertas)
    assert r.resumo["Total"] == "R$ 5.997,00 à vista ou 12x de R$ 588,89 = R$ 7.066,68"
    assert r.resumo["Expira"] == "Grupo de suporte no WhatsApp (1 ano)"


def test_regras_recorrente_e_renovacao_contra_config():
    texto = ler_texto("Pilates Club")
    coleta = Coleta(trechos=[
        Trecho(citacao="O Pilates Club é uma assinatura mensal", componente="Pilates Club",
               assunto="forma_de_cobranca"),
    ])
    raciocinio = Raciocinio(
        componentes=[ComponenteIA(nome="Pilates Club", tipo="assinatura_recorrente", prazo=None,
                                  renovacao="renova_automaticamente", provas=[1])],
        alertas=[],
    )
    cfg = ConfigOferta(**EXEMPLOS["Pilates Club"]["config"])
    r = analisar(texto, cfg, Falso(coleta), Falso(raciocinio))
    regras = [a for a in r.alertas if a.origem == "Regra" and a.tipo == "contradicao"]
    assert len(regras) == 2  # renova × não renova; recorrente × compra única
    assert "⚠️" in r.resumo["Renova"]


def test_pagina_clara_sem_alerta_de_prazo():
    texto = ler_texto("Sobremesas na Travessa")
    coleta = Coleta(trechos=[
        Trecho(citacao="Você tem 1 ano de acesso a partir da data do pagamento.",
               componente="Sobremesas na Travessa", assunto="prazo_de_acesso"),
    ])
    raciocinio = Raciocinio(
        componentes=[ComponenteIA(nome="Sobremesas na Travessa", tipo="com_prazo", prazo="1 ano",
                                  renovacao="nao_informado", provas=[1])],
        alertas=[],
    )
    cfg = ConfigOferta(**EXEMPLOS["Sobremesas na Travessa"]["config"])
    r = analisar(texto, cfg, Falso(coleta), Falso(raciocinio))
    assert [a.tipo for a in r.alertas] == ["informacao"]  # só o aviso do total parcelado
    assert r.resumo["Renova"].startswith("Não")


def test_regra_lacuna_so_com_sinal_de_recorrencia():
    texto = ler_texto("Pilates Club")
    coleta = Coleta(trechos=[
        Trecho(citacao="Plano Anual\nAcesso completo\n12 meses no Clube", componente="Pilates Club",
               assunto="prazo_de_acesso"),
    ])
    cfg = ConfigOferta(**EXEMPLOS["Pilates Club"]["config"])

    def rodar(sinal, fim):
        raciocinio = Raciocinio(componentes=[ComponenteIA(
            nome="Pilates Club", tipo="com_prazo", prazo="12 meses", renovacao="nao_informado",
            sinal_de_recorrencia=sinal, fim_do_prazo_explicado=fim, provas=[1])], alertas=[])
        return [a for a in analisar(texto, cfg, Falso(coleta), Falso(raciocinio)).alertas if a.tipo == "lacuna"]

    assert len(rodar(sinal=True, fim=False)) == 1
    assert rodar(sinal=False, fim=False) == []  # prazo claro, pago uma vez: não é lacuna
    assert rodar(sinal=True, fim=True) == []


def test_modo_demonstracao_carrega_todas_as_rodadas_salvas():
    """Todo exemplo tem um resultado salvo da v4 em cada rodada registrada, e ele volta a ser um Resultado."""
    import json

    from exemplos import RODADAS, arquivo_rodada
    from raio_x import Resultado, resultado_de_dict

    assert set(RODADAS) == set(EXEMPLOS)
    for nome in EXEMPLOS:
        for n in range(1, len(RODADAS[nome]) + 1):
            r = resultado_de_dict(json.loads(arquivo_rodada(nome, n).read_text(encoding="utf-8")))
            assert isinstance(r, Resultado) and r.trechos, (nome, n)
            assert any(a.tipo == "informacao" for a in r.alertas), (nome, n)  # aviso do total parcelado


def test_rodada_padrao_e_a_mais_frequente_com_empate_na_menor():
    from exemplos import acertos, rodada_padrao

    assert rodada_padrao("Facial Academy — Black Vitalícia") == 2  # "só a renovação" aparece em r2 e r4
    assert rodada_padrao("Pilates Club") == 1
    assert rodada_padrao("Super Combo Vitalício") == 1  # empate 2 × 2: a de número menor
    assert rodada_padrao("Lycurgo Vitalícia") == 1  # empate 1 × 1: a de número menor
    assert acertos("Facial Academy — Black Vitalícia") == (1, 4)
    assert acertos("Lycurgo Vitalícia") == (1, 2)
    # o placar estrito por rodada (3, 3, 4, 3 de 4) bate com o registro do CLAUDE.md
    from exemplos import RODADAS
    ajuste = [n for n, ex in EXEMPLOS.items() if not ex.get("caso_novo")]
    assert [sum(RODADAS[n][i]["bateu"] for n in ajuste) for i in range(4)] == [3, 3, 4, 3]


def test_sem_trechos_nao_chama_segunda_etapa():
    raciocinador = Falso(Raciocinio(componentes=[], alertas=[]))
    r = analisar("Página sem nada relevante.", config(parcelas=1, valor_parcela=997.0),
                 Falso(Coleta(trechos=[])), raciocinador)
    assert raciocinador.recebido is None
    assert r.alertas == []
