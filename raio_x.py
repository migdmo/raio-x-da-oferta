"""Lógica do Raio-X da Oferta.

Fluxo em duas etapas de IA, com verificação no meio:

1. COLETA (IA): lê a página inteira e copia, literalmente, todos os trechos que falam de
   prazo de acesso, renovação, forma de cobrança ou valor por período. Não interpreta nada.
2. VERIFICAÇÃO (Python): cada trecho precisa existir de verdade na página.
   O que não existe é descartado (anti-alucinação).
3. RACIOCÍNIO (IA): recebe só os trechos verificados, numerados, e a configuração da oferta.
   Devolve os componentes do produto e os alertas, apontando os NÚMEROS dos trechos como prova.
   Como só pode citar trechos já verificados, não consegue inventar citação.
4. REGRAS (Python): comparações objetivas com a configuração e cálculo do total parcelado.
5. RESUMO (Python): o que é para sempre, o que expira, o que renova e o total.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Literal

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Etapa 1: COLETA de trechos (saída estruturada)
# ---------------------------------------------------------------------------


class Trecho(BaseModel):
    citacao: str = Field(
        description="Trecho copiado LITERALMENTE da página, com no máximo 250 caracteres. Não corrija nem resuma."
    )
    componente: str = Field(
        description=(
            "A que parte da oferta o trecho se refere: o produto principal, um curso, um bônus, "
            "um grupo, uma assinatura, outro plano mencionado, ou 'oferta inteira'."
        )
    )
    assunto: Literal["prazo_de_acesso", "renovacao", "forma_de_cobranca", "valor_por_periodo"]


class Coleta(BaseModel):
    trechos: list[Trecho]


SISTEMA_COLETA = """Você coleta evidências em páginas de vendas de produtos digitais (cursos, assinaturas, comunidades).

Copie LITERALMENTE da página todos os trechos que falam de:
- prazo_de_acesso: por quanto tempo algo fica disponível ("vitalício", "para sempre", "12 meses de acesso", "1 ano", "sem prazo");
- renovacao: se algo renova, termina, se a cobrança se repete, como cancelar;
- forma_de_cobranca: pagamento único, assinatura, mensalidade, plano anual, parcelamento;
- valor_por_periodo: valores atribuídos a um período ("R$ 678/ano", tabelas com valores por ano ou por mês).

Regras:
1. Percorra a página INTEIRA: título, listas de bônus, quadros de comparação, tabelas, notas, rodapé e cada resposta do FAQ.
2. Inclua também trechos sobre OUTROS planos citados na página (por exemplo, um FAQ sobre a assinatura anual).
3. TABELAS: copie cada linha de tabela que tenha valores ou prazos por período como um trecho separado (o nome do \
item e todos os valores dessa linha), e a linha de cabeçalho que diz o que é cada coluna como outro trecho.
3b. LISTAS DE ITENS E BÔNUS: para cada item incluso, copie o trecho que dá o prazo dele (ex.: "X meses de acesso a ..."), \
mesmo que seja curto, e o trecho que dá o valor dele por período, se houver.
4. CONTEXTO: quando um rótulo curto só faz sentido com um contexto (coluna de um quadro comparativo, "a partir de [data]", \
"depois da promoção", "no plano X"), colete também a frase ou o cabeçalho que diz a quem ou a quando ele se aplica.
5. Copie o texto exatamente como está. Não junte frases distantes num mesmo trecho; use um trecho para cada uma.
6. Não interprete, não avalie e não resuma. Só colete.
7. Na dúvida se um trecho é relevante, inclua."""

HUMANO_COLETA = """Página de vendas:
<<<
{texto}
>>>"""


# ---------------------------------------------------------------------------
# Etapa 3: RACIOCÍNIO sobre os trechos verificados (saída estruturada)
# ---------------------------------------------------------------------------


class ComponenteIA(BaseModel):
    nome: str = Field(description="Nome curto do componente, como aparece na página.")
    tipo: Literal["vitalicio", "com_prazo", "assinatura_recorrente", "nao_informado"] = Field(
        description=(
            "vitalicio: a página diz que o acesso não expira. "
            "com_prazo: a página dá um prazo de acesso pago de uma vez. "
            "assinatura_recorrente: a página diz que há cobrança periódica (mensalidade, renovação paga). "
            "nao_informado: a página não diz por quanto tempo vale."
        )
    )
    prazo: str | None = Field(description="Prazo como escrito na página (ex.: '12 meses'), ou null.")
    renovacao: Literal["renova_automaticamente", "nao_renova", "nao_informado"] = Field(
        description=(
            "O que a PÁGINA diz sobre renovação deste componente (não use a configuração). "
            "nao_renova só se um trecho disser que não renova, que não há nova cobrança ou que o acesso termina."
        )
    )
    sinal_de_recorrencia: bool = Field(
        default=False,
        description=(
            "true se algum trecho sobre ESTE componente fala em assinatura, mensalidade, plano, clube, renovação, "
            "valor por período, ou incentiva a ficar por mais tempo."
        ),
    )
    fim_do_prazo_explicado: bool = Field(
        default=True,
        description=(
            "Só para componentes com prazo: true se algum trecho diz o que acontece quando o prazo acaba "
            "(renova, cobra de novo ou o acesso termina). false se nenhum trecho diz."
        ),
    )
    provas: list[int] = Field(description="Números dos trechos que sustentam esta classificação.")


class AlertaIA(BaseModel):
    tipo: Literal["contradicao", "lacuna"]
    titulo: str = Field(description="Uma frase curta descrevendo o problema.")
    explicacao: str = Field(description="Explicação em linguagem simples, para o produtor entender o que corrigir.")
    provas: list[int] = Field(description="Números dos trechos que mostram o problema.")


class Raciocinio(BaseModel):
    analise: str = Field(
        default="",
        description=(
            "Rascunho, escrito ANTES dos componentes e alertas: para cada componente, liste o que cada trecho diz "
            "sobre prazo, renovação e cobrança, e compare os trechos entre si e com a configuração."
        ),
    )
    componentes: list[ComponenteIA]
    alertas: list[AlertaIA]


SISTEMA_RACIOCINIO = """Você é o Raio-X da Oferta. Recebe (a) trechos já verificados de uma página de vendas, \
numerados, e (b) a configuração da oferta cadastrada na plataforma, que é a fonte da verdade sobre a cobrança.

Pense como um comprador cuidadoso: ele lê só a página (não vê a configuração) e quer saber o que é para sempre, \
o que expira, o que renova e quanto paga.

Sua tarefa:
1. ANÁLISE (campo "analise", preencha primeiro): para cada componente, anote o que cada trecho diz sobre prazo, \
renovação e forma de cobrança. Depois compare TODOS os pares de trechos sobre o mesmo assunto, mesmo que estejam \
longe um do outro na página (por exemplo, o topo da página e uma resposta do FAQ), e compare-os com a configuração.
2. Liste os COMPONENTES vendidos nesta oferta (produto principal, cursos, bônus, grupos, assinaturas) com o tipo, \
o prazo e a renovação, apontando os números dos trechos que provam cada classificação. Não liste como componente \
outro plano que a página só menciona (ex.: um plano mais caro ou antigo); se um trecho sobre ele puder ser lido como \
valendo para esta oferta, isso vira um alerta (regra b), não um componente. Classifique a renovação e o fim do prazo \
só pelo que a página diz.
3. Liste os ALERTAS:
   - contradicao: quando
     a) dois trechos dizem coisas incompatíveis sobre prazo, renovação ou forma de cobrança do mesmo componente \
(ex.: um diz que é mensal e outro diz que é anual de valor único; um diz que não renova e outro diz que renova). \
Isso vale mesmo que a configuração confirme um dos lados: o comprador lê os dois;
     b) um trecho sobre renovação, cancelamento ou cobrança fala de "outro" plano, mas o nome desse plano se confunde \
com o da oferta (compartilha palavras com ele) ou é genérico, e a página não diz se a regra vale ou não para esta oferta;
     c) um benefício com prazo é apresentado ou somado como se durasse mais do que o prazo que a própria página dá a ele \
(ex.: algo com prazo de um período aparece com valor em vários períodos numa tabela ou num cálculo de economia);
     d) a página descreve a cobrança de um jeito diferente da configuração da oferta.
   - NÃO é contradição: trechos que a própria página liga claramente a outra situação, como outro plano com nome \
distinto, uma condição futura ou passada ("a partir de [data]", "depois da promoção", "antes"), ou um preço "de/por". \
Também não é contradição quando um componente é vitalício e outro tem prazo, se a página diz qual é qual.
   - lacuna: NÃO crie alertas de lacuna. Em vez disso, preencha com cuidado, em cada componente, os campos \
"sinal_de_recorrencia" e "fim_do_prazo_explicado", olhando só a página (o comprador não vê a configuração). \
O sistema gera a lacuna a partir deles. Uma informação que FALTA nunca é contradição: contradição exige dois \
trechos (ou um trecho e a configuração) que dizem coisas incompatíveis.
   - sinal_de_recorrencia é true quando a página usa, para o componente, palavras como assinatura, mensal, \
mensalidade, plano anual, clube, membro, renovação, "/ano", "/mês", ou convida a ficar mais tempo. Basta um trecho, \
mesmo que outro trecho diga o contrário.
4. Cada alerta precisa de pelo menos um número de trecho como prova. Um alerta por problema: se há dois problemas \
diferentes (por exemplo, um sobre renovação e outro sobre o prazo de um bônus), crie dois alertas, cada um só com \
as provas dele. Uma tabela de "quanto custaria comprar separado" com valores por período não é, sozinha, \
contradição com um acesso vitalício; só é problema se somar como valor de um período algo que, pela própria \
página, não dura esse período.
5. Não julgue legalidade, preço, qualidade ou técnica de venda. Foque só em prazo, renovação e cobrança.
6. Se tudo estiver claro e coerente, devolva a lista de alertas vazia. Não invente problemas."""

HUMANO_RACIOCINIO = """Configuração da oferta (fonte da verdade sobre a cobrança):
{config}

Trechos verificados da página:
{trechos}"""


def criar_analisador(chave: str, modelo: str = "gpt-4.1-mini", modelo_raciocinio: str | None = None):
    """Devolve as duas cadeias: (coletor, raciocinador).

    `modelo_raciocinio` permite usar um modelo diferente só na etapa 3 (por padrão, o mesmo).
    """
    llm = ChatOpenAI(model=modelo, temperature=0, api_key=chave)
    llm_raciocinio = ChatOpenAI(model=modelo_raciocinio, temperature=0, api_key=chave) if modelo_raciocinio else llm
    coletor = ChatPromptTemplate.from_messages(
        [("system", SISTEMA_COLETA), ("human", HUMANO_COLETA)]
    ) | llm.with_structured_output(Coleta)
    raciocinador = ChatPromptTemplate.from_messages(
        [("system", SISTEMA_RACIOCINIO), ("human", HUMANO_RACIOCINIO)]
    ) | llm_raciocinio.with_structured_output(Raciocinio)
    return coletor, raciocinador


# ---------------------------------------------------------------------------
# Etapa 2: VERIFICAÇÃO das citações (anti-alucinação)
# ---------------------------------------------------------------------------

TAMANHO_MINIMO = 8  # trechos muito curtos ("1 ano") não valem como prova sozinhos
SEMELHANCA_MINIMA = 0.9  # parte da citação que precisa aparecer igual, em sequência, na página


def normalizar(texto: str) -> str:
    """Deixa o texto comparável: minúsculas, aspas e travessões padronizados, espaços únicos."""
    texto = unicodedata.normalize("NFKC", texto).lower()
    texto = re.sub(r"[“”«»„]", '"', texto)
    texto = re.sub(r"[‘’´`]", "'", texto)
    texto = re.sub(r"[–—−]", "-", texto)
    texto = re.sub(r"\s+", " ", texto)
    return texto.strip()


def localizar(citacao: str, pagina_normalizada: str) -> str | None:
    """Procura a citação na página.

    Devolve o texto que deve ser mostrado como prova, ou None se a citação não existe.
    - Igual (ignorando maiúsculas, espaços e aspas): devolve a citação.
    - Com '...' ou '[...]': cada parte precisa existir.
    - Quase igual (ex.: a IA trocou um sinal de pontuação): devolve o TRECHO REAL da página.
    """
    cit = normalizar(citacao).strip(" \"'")
    partes = [p.strip(" .\"'") for p in re.split(r"\[\.\.\.\]|\.\.\.|…", cit)]
    partes = [p for p in partes if p]
    if not partes or any(len(p) < TAMANHO_MINIMO for p in partes):
        return None

    if all(p in pagina_normalizada for p in partes):
        return citacao.strip()

    if len(partes) == 1:
        alvo = partes[0]
        sm = SequenceMatcher(None, pagina_normalizada, alvo, autojunk=False)
        m = sm.find_longest_match(0, len(pagina_normalizada), 0, len(alvo))
        if m.size >= SEMELHANCA_MINIMA * len(alvo):
            inicio = max(0, m.a - m.b)
            return pagina_normalizada[inicio: inicio + len(alvo)]
    return None


def citacao_existe(citacao: str, pagina_normalizada: str) -> bool:
    return localizar(citacao, pagina_normalizada) is not None


# ---------------------------------------------------------------------------
# Configuração da oferta, alertas e regras objetivas
# ---------------------------------------------------------------------------


@dataclass
class ConfigOferta:
    """O que está cadastrado na plataforma (a fonte da verdade sobre a cobrança)."""

    tipo_cobranca: Literal["compra_unica", "assinatura_mensal", "assinatura_anual"]
    prazo_meses: int | None  # None = vitalício
    renova_automaticamente: bool
    preco_a_vista: float
    parcelas: int
    valor_parcela: float

    @property
    def total_parcelado(self) -> float:
        return round(self.parcelas * self.valor_parcela, 2)

    def descrever(self) -> str:
        cobranca = {
            "compra_unica": "compra única (paga uma vez)",
            "assinatura_mensal": "assinatura com cobrança mensal",
            "assinatura_anual": "assinatura com cobrança anual",
        }[self.tipo_cobranca]
        acesso = "vitalício" if self.prazo_meses is None else f"{self.prazo_meses} meses"
        renova = "sim" if self.renova_automaticamente else "não"
        return (
            f"- Tipo de cobrança: {cobranca}\n"
            f"- Prazo de acesso: {acesso}\n"
            f"- Renova automaticamente: {renova}\n"
            f"- Preço à vista: {brl(self.preco_a_vista)}\n"
            f"- Parcelamento: {self.parcelas}x de {brl(self.valor_parcela)}"
        )


@dataclass
class Componente:
    nome: str
    tipo: str
    prazo: str | None
    renovacao: str
    citacoes: list[str] = field(default_factory=list)
    sinal_de_recorrencia: bool = False
    fim_do_prazo_explicado: bool = True


@dataclass
class Alerta:
    tipo: Literal["contradicao", "lacuna", "informacao"]
    origem: Literal["IA", "Regra"]
    titulo: str
    explicacao: str
    citacoes: list[str] = field(default_factory=list)


def brl(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def regras_objetivas(config: ConfigOferta, componentes: list[Componente]) -> list[Alerta]:
    alertas: list[Alerta] = []

    # Regra 1: a oferta não renova, mas a página diz que um componente renova.
    if not config.renova_automaticamente:
        for c in componentes:
            if c.renovacao == "renova_automaticamente":
                alertas.append(Alerta(
                    tipo="contradicao",
                    origem="Regra",
                    titulo=f"A página diz que \"{c.nome}\" renova automaticamente, mas a oferta não renova",
                    explicacao=(
                        "A configuração da oferta não tem renovação automática. "
                        "Ou a página está desatualizada, ou a configuração está errada."
                    ),
                    citacoes=c.citacoes,
                ))

    # Regra 2: a oferta é compra única, mas a página descreve cobrança recorrente.
    if config.tipo_cobranca == "compra_unica":
        for c in componentes:
            if c.tipo == "assinatura_recorrente":
                alertas.append(Alerta(
                    tipo="contradicao",
                    origem="Regra",
                    titulo=f"A página descreve \"{c.nome}\" como cobrança recorrente, mas a oferta é compra única",
                    explicacao="O comprador pode esperar cobranças periódicas que não existem, ou o contrário.",
                    citacoes=c.citacoes,
                ))

    # Regra 4 (lacuna): componente com prazo, com sinais de recorrência na página (assinatura, plano, clube,
    # valor por período...), e nenhum trecho diz o que acontece quando o prazo acaba.
    # Um acesso com prazo claro e pago uma vez, sem sinal de recorrência, não gera lacuna.
    for c in componentes:
        if c.tipo == "com_prazo" and c.sinal_de_recorrencia and not c.fim_do_prazo_explicado:
            prazo = f" ({c.prazo})" if c.prazo else ""
            alertas.append(Alerta(
                tipo="lacuna",
                origem="Regra",
                titulo=f"A página não diz o que acontece com \"{c.nome}\" quando o prazo{prazo} acaba",
                explicacao=(
                    "A página fala em assinatura, plano ou valor por período, mas não diz se, no fim do prazo, "
                    "o acesso termina, renova ou gera nova cobrança. O comprador fica sem saber."
                ),
                citacoes=c.citacoes,
            ))

    # Regra 3: o total parcelado é maior que o preço à vista.
    if config.parcelas > 1 and config.total_parcelado > config.preco_a_vista * 1.001:
        acrescimo = (config.total_parcelado / config.preco_a_vista - 1) * 100
        alertas.append(Alerta(
            tipo="informacao",
            origem="Regra",
            titulo=f"Total parcelado: {brl(config.total_parcelado)} ({acrescimo:.0f}% acima do à vista)",
            explicacao=(
                f"{config.parcelas}x de {brl(config.valor_parcela)} somam {brl(config.total_parcelado)}, "
                f"contra {brl(config.preco_a_vista)} à vista. Mostre o total ao lado da parcela."
            ),
        ))

    return alertas


# ---------------------------------------------------------------------------
# Resultado final e resumo em quatro campos
# ---------------------------------------------------------------------------


@dataclass
class Resultado:
    componentes: list[Componente]
    alertas: list[Alerta]
    resumo: dict[str, str]
    trechos: list[str]
    citacoes_descartadas: list[str]


def resultado_de_dict(d: dict) -> Resultado:
    """Reconstrói um Resultado salvo em JSON (modo demonstração, sem chamar a IA)."""
    return Resultado(
        componentes=[Componente(**c) for c in d["componentes"]],
        alertas=[Alerta(**a) for a in d["alertas"]],
        resumo=d["resumo"],
        trechos=d["trechos"],
        citacoes_descartadas=d["citacoes_descartadas"],
    )


def montar_resumo(config: ConfigOferta, componentes: list[Componente]) -> dict[str, str]:
    para_sempre = [c.nome for c in componentes if c.tipo == "vitalicio"]
    expira = [f"{c.nome} ({c.prazo})" if c.prazo else c.nome for c in componentes if c.tipo == "com_prazo"]
    renova = [
        c.nome for c in componentes
        if c.tipo == "assinatura_recorrente" or c.renovacao == "renova_automaticamente"
    ]
    sem_info = [c.nome for c in componentes if c.tipo == "nao_informado"]

    if config.renova_automaticamente:
        renova_texto = "Sim, segundo a configuração da oferta."
        if renova:
            renova_texto += " Na página: " + "; ".join(renova)
    else:
        renova_texto = "Não, segundo a configuração da oferta."
        if renova:
            renova_texto += " ⚠️ Mas a página fala em renovação ou cobrança recorrente para: " + "; ".join(renova)

    total = f"{brl(config.preco_a_vista)} à vista"
    if config.parcelas > 1:
        total += f" ou {config.parcelas}x de {brl(config.valor_parcela)} = {brl(config.total_parcelado)}"

    return {
        "Para sempre": "; ".join(para_sempre) or "Nada é descrito como vitalício.",
        "Expira": "; ".join(expira) or "Nada é descrito com prazo.",
        "Renova": renova_texto,
        "Total": total,
        "Sem informação de prazo": "; ".join(sem_info),
    }


def formatar_trechos(trechos: list[Trecho]) -> str:
    return "\n".join(
        f'[{i}] (sobre: {t.componente}; assunto: {t.assunto}) "{t.citacao}"' for i, t in enumerate(trechos, 1)
    )


def provas_para_citacoes(provas: list[int], trechos: list[Trecho]) -> list[str]:
    """Converte números de trechos em citações, ignorando números que não existem."""
    vistos: list[str] = []
    for n in provas:
        if 1 <= n <= len(trechos) and trechos[n - 1].citacao not in vistos:
            vistos.append(trechos[n - 1].citacao)
    return vistos


def analisar(texto: str, config: ConfigOferta, coletor, raciocinador) -> Resultado:
    pagina = normalizar(texto)

    # 1 e 2: coleta e verificação
    coleta: Coleta = coletor.invoke({"texto": texto})
    verificados: list[Trecho] = []
    descartadas: list[str] = []
    for t in coleta.trechos:
        real = localizar(t.citacao, pagina)
        if real is None:
            descartadas.append(t.citacao)
        else:
            verificados.append(Trecho(citacao=real, componente=t.componente, assunto=t.assunto))

    # 3: raciocínio só sobre trechos verificados
    if verificados:
        raciocinio: Raciocinio = raciocinador.invoke({
            "config": config.descrever(),
            "trechos": formatar_trechos(verificados),
        })
    else:
        raciocinio = Raciocinio(componentes=[], alertas=[])

    componentes = [
        Componente(nome=c.nome, tipo=c.tipo, prazo=c.prazo, renovacao=c.renovacao,
                   citacoes=provas_para_citacoes(c.provas, verificados),
                   sinal_de_recorrencia=c.sinal_de_recorrencia,
                   fim_do_prazo_explicado=c.fim_do_prazo_explicado)
        for c in raciocinio.componentes
    ]
    componentes = [c for c in componentes if c.citacoes]  # sem prova, não entra

    alertas = [
        Alerta(tipo=a.tipo, origem="IA", titulo=a.titulo, explicacao=a.explicacao,
               citacoes=provas_para_citacoes(a.provas, verificados))
        for a in raciocinio.alertas
    ]
    alertas = [a for a in alertas if a.citacoes]  # alerta sem prova é descartado

    # 4: regras objetivas
    alertas += regras_objetivas(config, componentes)
    ordem = {"contradicao": 0, "lacuna": 1, "informacao": 2}
    alertas.sort(key=lambda a: ordem[a.tipo])

    # 5: resumo
    return Resultado(
        componentes=componentes,
        alertas=alertas,
        resumo=montar_resumo(config, componentes),
        trechos=[t.citacao for t in verificados],
        citacoes_descartadas=descartadas,
    )
