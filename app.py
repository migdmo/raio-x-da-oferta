import json
import os

import streamlit as st
from dotenv import load_dotenv

from avaliar import GABARITO
from exemplos import EXEMPLOS, RODADAS, acertos, arquivo_rodada, ler_texto, rodada_padrao
from raio_x import ConfigOferta, analisar, criar_analisador, resultado_de_dict

# --- Configuração -----------------------------------------------------------
MODELO = "gpt-4.1-mini"  # coleta de trechos (tarefa de cópia: o modelo menor dá conta)
MODELO_RACIOCINIO = "gpt-4.1"  # análise: com o mini, os resultados variavam muito (ver CLAUDE.md)
LIMITE_CARACTERES = 40_000  # evita textos gigantes (custo e lentidão)

# Modo demonstração: ao clicar num exemplo, a tela mostra uma rodada salva da v4 (sem gastar tokens).
# A rodada padrão é a que mostra o resultado MAIS FREQUENTE do caso (não a melhor); o seletor
# deixa ver as outras. Ver exemplos.py (RODADAS, rodada_padrao).
PLACAR_GERAL = "Placar geral da v4 nos 4 casos de ajuste (critério estrito), rodadas 1 a 4: 3, 3, 4, 3 de 4."

TIPOS_COBRANCA = {
    "Compra única": "compra_unica",
    "Assinatura mensal": "assinatura_mensal",
    "Assinatura anual": "assinatura_anual",
}

st.set_page_config(page_title="Raio-X da Oferta", page_icon="🔎", layout="wide")

# Localmente, a chave vem do .env. No Streamlit Cloud, vem dos "secrets",
# que também ficam disponíveis como variável de ambiente.
load_dotenv()
api_key = os.getenv("OPENAI_API_KEY")


@st.cache_resource
def obter_analisador(chave: str):
    return criar_analisador(chave, MODELO, MODELO_RACIOCINIO)


# --- Estado inicial dos campos ----------------------------------------------
PADRAO = {
    "texto": "",
    "tipo": "Compra única",
    "vitalicio": True,
    "meses": 12,
    "renova": False,
    "a_vista": 0.0,
    "parcelas": 1,
    "valor_parcela": 0.0,
    "nota": "",
    "origem": None,  # "salvo" (modo demonstração) ou "ao_vivo"
    "exemplo": None,
}
for chave, valor in PADRAO.items():
    st.session_state.setdefault(chave, valor)


def carregar_salvo(nome: str, rodada: int):
    """Lê o resultado salvo da v4 para um exemplo e uma rodada. Devolve None se o arquivo não existir."""
    arquivo = arquivo_rodada(nome, rodada)
    if not arquivo.exists():
        return None
    return resultado_de_dict(json.loads(arquivo.read_text(encoding="utf-8")))


def trocar_rodada():
    """Chamada pelo seletor: mostra outra rodada salva do mesmo exemplo."""
    salvo = carregar_salvo(st.session_state.exemplo, st.session_state.rodada)
    if salvo is not None:
        st.session_state.resultado = salvo


def ao_editar():
    """Se o usuário mexe no texto ou na configuração, o resultado salvo deixa de valer para a tela."""
    if st.session_state.get("origem") == "salvo":
        st.session_state.pop("resultado", None)
        st.session_state.origem = None
        st.session_state.nota = (
            "Você alterou o exemplo. O resultado salvo foi ocultado: use **Analisar ao vivo** para analisar esta versão."
        )


def carregar_exemplo(nome: str):
    """Preenche a tela com um caso real. Roda antes de a tela ser redesenhada."""
    ex = EXEMPLOS[nome]
    cfg = ex["config"]
    st.session_state.texto = ler_texto(nome)
    st.session_state.tipo = next(k for k, v in TIPOS_COBRANCA.items() if v == cfg["tipo_cobranca"])
    st.session_state.vitalicio = cfg["prazo_meses"] is None
    st.session_state.meses = cfg["prazo_meses"] or 12
    st.session_state.renova = cfg["renova_automaticamente"]
    st.session_state.a_vista = cfg["preco_a_vista"]
    st.session_state.parcelas = cfg["parcelas"]
    st.session_state.valor_parcela = cfg["valor_parcela"]
    st.session_state.nota = f"Exemplo carregado: **{nome}**. {ex['nota']}"
    st.session_state.exemplo = nome
    st.session_state.rodada = rodada_padrao(nome)
    salvo = carregar_salvo(nome, st.session_state.rodada)
    if salvo is None:
        st.session_state.pop("resultado", None)
        st.session_state.origem = None
    else:
        st.session_state.resultado = salvo
        st.session_state.origem = "salvo"


# --- Barra lateral -----------------------------------------------------------
with st.sidebar:
    st.header("Exemplos reais")
    st.caption("Páginas de vendas auditadas em novembro de 2026.")
    for nome, ex in EXEMPLOS.items():
        if ex.get("caso_novo"):
            continue
        st.button(nome, on_click=carregar_exemplo, args=(nome,), use_container_width=True)
    novos = [nome for nome, ex in EXEMPLOS.items() if ex.get("caso_novo")]
    if novos:
        st.caption("Caso novo, não usado nos ajustes:")
        for nome in novos:
            st.button(f"🆕 {nome}", on_click=carregar_exemplo, args=(nome,), use_container_width=True)
    st.divider()
    st.caption(
        "O Raio-X **sinaliza**; uma pessoa de Operações **decide**. "
        "Primeiro a IA coleta os trechos da página sobre prazo, renovação e cobrança; "
        "o Python confere se cada um existe de verdade; só então a IA analisa, "
        "usando apenas trechos verificados como prova."
    )

# --- Cabeçalho ---------------------------------------------------------------
st.title("🔎 Raio-X da Oferta")
st.caption(
    "Antes de publicar uma oferta: o que é para sempre, o que expira, o que renova "
    "e quanto custa no total, com a prova de cada ponto na própria página."
)

if st.session_state.nota:
    st.info(st.session_state.nota)

# --- Entradas ----------------------------------------------------------------
col_texto, col_config = st.columns([3, 2])

with col_texto:
    st.subheader("1. Página de vendas")
    st.text_area("Cole o texto completo (abra o FAQ antes de copiar)", key="texto", height=420, on_change=ao_editar)

with col_config:
    st.subheader("2. Configuração da oferta")
    st.caption("Como a oferta está cadastrada na plataforma.")
    st.selectbox("Tipo de cobrança", list(TIPOS_COBRANCA), key="tipo", on_change=ao_editar)
    st.checkbox("Acesso vitalício", key="vitalicio", on_change=ao_editar)
    if not st.session_state.vitalicio:
        st.number_input("Prazo de acesso (meses)", min_value=1, max_value=120, step=1, key="meses", on_change=ao_editar)
    st.checkbox("Renova automaticamente", key="renova", on_change=ao_editar)
    st.number_input("Preço à vista (R$)", min_value=0.0, step=1.0, format="%.2f", key="a_vista", on_change=ao_editar)
    c1, c2 = st.columns(2)
    c1.number_input("Parcelas", min_value=1, max_value=24, step=1, key="parcelas", on_change=ao_editar)
    c2.number_input("Valor da parcela (R$)", min_value=0.0, step=1.0, format="%.2f", key="valor_parcela", on_change=ao_editar)

# --- Análise -----------------------------------------------------------------
st.caption(
    "Os exemplos da barra lateral abrem com um resultado salvo, sem gastar tokens. "
    "Para texto colado, ou para rodar de novo, use a análise ao vivo (chama a OpenAI)."
)
if st.button("Analisar ao vivo (gasta tokens)", type="primary"):
    texto = st.session_state.texto
    if not api_key:
        st.error("Chave da OpenAI não encontrada. Confira o arquivo .env (OPENAI_API_KEY=...).")
        st.stop()
    if not texto.strip():
        st.error("Cole o texto da página antes de analisar.")
        st.stop()
    if len(texto) > LIMITE_CARACTERES:
        st.error(f"Texto muito longo ({len(texto):,} caracteres). O limite é {LIMITE_CARACTERES:,}.")
        st.stop()
    if st.session_state.a_vista <= 0:
        st.error("Informe o preço à vista da oferta.")
        st.stop()

    config = ConfigOferta(
        tipo_cobranca=TIPOS_COBRANCA[st.session_state.tipo],
        prazo_meses=None if st.session_state.vitalicio else int(st.session_state.meses),
        renova_automaticamente=st.session_state.renova,
        preco_a_vista=float(st.session_state.a_vista),
        parcelas=int(st.session_state.parcelas),
        valor_parcela=float(st.session_state.valor_parcela),
    )

    with st.spinner("Coletando os trechos da página, conferindo cada um e analisando..."):
        try:
            coletor, raciocinador = obter_analisador(api_key)
            st.session_state.resultado = analisar(texto, config, coletor, raciocinador)
            st.session_state.origem = "ao_vivo"
        except Exception as erro:  # mostra o erro na tela em vez de quebrar o app
            st.error(f"Erro na análise: {erro}")
            st.stop()

# --- Resultado ---------------------------------------------------------------
resultado = st.session_state.get("resultado")
if resultado:
    st.divider()
    if st.session_state.get("origem") == "salvo":
        nome = st.session_state.exemplo
        rodadas = RODADAS[nome]
        bateram, total = acertos(nome)
        padrao = rodada_padrao(nome)
        st.radio(
            "Rodada salva",
            options=list(range(1, total + 1)),
            format_func=lambda n: f"{n} (padrão)" if n == padrao else str(n),
            key="rodada",
            horizontal=True,
            on_change=trocar_rodada,
        )
        atual = rodadas[st.session_state.rodada - 1]
        st.info(
            f"📁 **Este caso bateu com o gabarito em {bateram} de {total} rodadas. "
            f"Troque a rodada para ver a variação.**  \n"
            f"Rodada {st.session_state.rodada}: {'✅ bateu' if atual['bateu'] else '❌ não bateu'} "
            f"({atual['categoria']}). Esperado: {GABARITO[nome]['descricao']}."
        )
        st.caption(
            f"A rodada padrão ({padrao}) é a que mostra o resultado mais frequente deste caso, não a melhor. "
            "Conferência estrita, feita à mão: o alerta precisa apontar o problema certo."
            + ("" if EXEMPLOS[nome].get("caso_novo") else f" {PLACAR_GERAL}")
        )
    else:
        st.caption("⚡ Análise ao vivo, feita agora. O resultado pode variar entre rodadas.")
    st.subheader("3. Resumo da oferta")
    r = resultado.resumo
    a, b = st.columns(2)
    a.markdown(f"**♾️ Para sempre**  \n{r['Para sempre']}")
    b.markdown(f"**⏳ Expira**  \n{r['Expira']}")
    a.markdown(f"**🔁 Renova**  \n{r['Renova']}")
    b.markdown(f"**💰 Total**  \n{r['Total']}")
    if r["Sem informação de prazo"]:
        st.caption(f"Sem informação de prazo na página: {r['Sem informação de prazo']}")

    st.subheader("4. Alertas")
    if not resultado.alertas:
        st.success("Nenhum alerta. A página explica com clareza prazo, renovação e cobrança.")
    rotulo = {"contradicao": "Contradição", "lacuna": "Lacuna", "informacao": "Informação"}
    caixa = {"contradicao": st.error, "lacuna": st.warning, "informacao": st.info}
    for alerta in resultado.alertas:
        caixa[alerta.tipo](f"**{rotulo[alerta.tipo]}** ({alerta.origem}) — {alerta.titulo}")
        with st.expander("Ver explicação e trechos da página"):
            st.write(alerta.explicacao)
            for cit in alerta.citacoes:
                st.markdown(f"> {cit}")

    with st.expander(f"Componentes encontrados na página ({len(resultado.componentes)})"):
        for c in resultado.componentes:
            st.markdown(f"**{c.nome}** — tipo: `{c.tipo}`, prazo: `{c.prazo or '—'}`, renovação: `{c.renovacao}`")
            for cit in c.citacoes:
                st.markdown(f"> {cit}")

    with st.expander(f"Trechos coletados e verificados na página ({len(resultado.trechos)})"):
        st.caption("A IA só pode usar estes trechos como prova. Todos foram conferidos no texto da página.")
        for i, t in enumerate(resultado.trechos, 1):
            st.markdown(f"{i}. {t}")

    if resultado.citacoes_descartadas:
        with st.expander(f"Citações descartadas por não existirem na página ({len(resultado.citacoes_descartadas)})"):
            st.caption("A IA devolveu estes trechos, mas eles não foram encontrados no texto. Por isso foram ignorados.")
            for cit in resultado.citacoes_descartadas:
                st.markdown(f"- {cit}")
