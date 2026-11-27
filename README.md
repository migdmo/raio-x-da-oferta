# Raio-X da Oferta

Protótipo do Desafio de Inovação YouShop 2027.

**Aplicativo publicado:** https://raio-x-da-oferta-mkeyakxxzsryqrqzbgdzrl.streamlit.app/

Os exemplos da barra lateral abrem com resultados salvos e não gastam tokens. A análise ao vivo é opcional.

## O problema
Antes de pagar por um produto digital, o comprador não consegue saber com clareza o que é para sempre, o que expira, o que renova e quanto vai pagar no total.
Essas informações ficam espalhadas no texto livre da página de vendas (título, tabelas, FAQ), às vezes se contradizem, e as plataformas não revisam a oferta antes de publicar.

## Como funciona
Quando o produtor cadastra uma oferta, o Raio-X lê a página inteira e a configuração da oferta:

1. **Coleta (IA, `gpt-4.1-mini`):** copia literalmente os trechos sobre prazo, renovação, cobrança e valor por período. Não interpreta.
2. **Verificação (Python):** confere se cada trecho existe de verdade na página. O que não existe é descartado.
3. **Raciocínio (IA, `gpt-4.1`):** recebe só os trechos verificados, numerados, e aponta contradições citando os números deles como prova. Por isso não consegue inventar uma citação.
4. **Regras (Python):** comparam a página com a configuração (renovação, cobrança recorrente), geram a **lacuna** (componente com prazo, com sinais de recorrência, sem dizer o que acontece no fim) e calculam o total parcelado.

Resultado: um resumo em 4 campos (para sempre, expira, renova, total) e alertas com o trecho literal da página.
**A IA sinaliza; uma pessoa de Operações decide.**

## Resultados (27/11/2026)
Quatro páginas reais, cada uma com um gabarito definido à mão:

- **Placar estrito da versão atual (v4), em 4 rodadas: 3, 3, 4 e 3 de 4 casos.** Na versão inicial, era 1 de 4.
- **Custo:** cerca de US$ 0,01 a 0,02 por análise.
- **Limites:**
  - O caso Facial Academy é instável: a contradição sobre renovação aparece em 3 de 4 rodadas, mas a do bônus de 1 ano somado em 3 anos só apareceu em 1.
  - O resultado varia entre rodadas, mesmo com `temperature=0`.
  - Os mesmos 4 casos serviram para ajustar os prompts **e** para avaliar, então o placar é otimista.
  - Teste de generalização numa página nova (Lycurgo Vitalícia), não usada nos ajustes: **1 de 2 rodadas**. Sobre prazo e renovação, não houve falso alerta em nenhuma das duas. Numa rodada, a IA apontou como contradição os preços diferentes para aluno e não aluno, que a página explica (falso positivo).

O detalhe de cada versão e rodada está no `CLAUDE.md` ("Registro de avaliações"); os resultados, em `resultados/`.

## Como rodar
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # e coloque sua chave da OpenAI
streamlit run app.py          # a tela
python avaliar.py             # roda os casos contra o gabarito (gasta tokens)
pip install pytest && pytest -q   # testes sem IA
```
