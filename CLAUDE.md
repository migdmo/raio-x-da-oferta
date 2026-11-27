# CLAUDE.md — Raio-X da Oferta

Contexto para o Claude Code. Leia inteiro antes de mexer no código.

## Quem e o quê
- **Autor:** Miguel, estudante de Ciência da Computação (4º semestre). Stack: Python, LangChain, Java/Spring, TypeScript/React, PostgreSQL.
- **Para quê:** protótipo do **Desafio de Inovação do Programa de Estágio YouShop 2027**. A entrega é de até 12 slides, com o link do protótipo.
- **Prazo final:** domingo, 29/11/2026, às 23h59 (horário de Brasília). Envio planejado até as 18h. **O protótipo precisa estar pronto e publicado no sábado, 28/11.**
- **A YouShop** é uma plataforma de vendas online (checkout, gateway, área de membros) que conecta marcas e produtores a creators.
- **Critérios de avaliação:** originalidade, raciocínio lógico, profundidade do diagnóstico, visão tecnológica (uso consciente da IA, com os limites reconhecidos), aplicabilidade e clareza.

## Problema (diagnóstico feito pelo Miguel)
Antes de pagar, o comprador de um produto digital não consegue saber com clareza **o que é para sempre, o que expira, o que renova e quanto vai pagar no total**. Essas informações ficam espalhadas no texto livre do produtor (título, quadros, tabelas, FAQ), às vezes se contradizem, e as plataformas (Hotmart, Kiwify) declaram por escrito que não fazem controle prévio da oferta.

Evidências: o caso pessoal do Miguel (curso de yoga que ele achou que era vitalício e era assinatura), reclamações públicas, uma auditoria de 15 anúncios reais (5 páginas incluídas) e os termos e o FAQ da YouShop.

**Lição da auditoria:** revisando à mão com os FAQs fechados, o Miguel classificou errado 2 de 5 páginas. Por isso o Raio-X lê a página **inteira** e cita o trecho de cada conclusão.

## A solução: Raio-X da Oferta (fase 1 = aprovação de produtos)
Quando o produtor cadastra uma oferta, o Raio-X lê a página de vendas e a configuração da oferta e entrega:
1. **Um resumo em 4 campos:** para sempre / expira e quando / renova / total à vista e parcelado.
2. **Alertas:**
   - **contradição:** trechos incompatíveis entre si ou com a configuração;
   - **lacuna:** um componente com prazo, sem dizer o que acontece no fim;
   - **informação:** por exemplo, o total parcelado.

**A IA sinaliza; uma pessoa de Operações decide.** Toda conclusão tem prova (trecho literal da página).

## Arquitetura (não mude sem motivo forte)
- `raio_x.py`: o cérebro.
  1. **Coleta (IA):** copia literalmente os trechos sobre prazo, renovação, cobrança e valor por período. Não interpreta.
  2. **Verificação (Python):** `localizar()` confere se cada trecho existe na página (normaliza espaços, maiúsculas e aspas; aceita `[...]`; aceita quase igual ≥ 90% e então devolve o texto real). O que não existe é descartado.
  3. **Raciocínio (IA):** recebe só os trechos verificados, numerados, e a configuração; devolve componentes e alertas apontando **números de trechos** como prova. Por isso não consegue inventar citação.
  4. **Regras (Python):** renova na página × não renova na configuração; recorrente na página × compra única; total parcelado acima do à vista.
  5. **Resumo (Python).**
- `app.py`: a tela em Streamlit (exemplos na barra lateral, texto + configuração, resumo, alertas, trechos verificados, citações descartadas).
- `exemplos.py` + `exemplos/*.txt`: os 4 casos reais, com textos copiados em 27/11 com os FAQs abertos.
- `avaliar.py`: roda os 4 casos com a OpenAI e compara com o gabarito. Salva em `resultados/`.
- `test_raio_x.py`: testes sem IA (`pytest -q`). Devem continuar passando.
- Modelo: `gpt-4.1-mini`, `temperature=0`, saída estruturada (Pydantic, `with_structured_output`).

## Gabarito (o que o Raio-X deve encontrar)
| Caso | Configuração | Esperado |
| --- | --- | --- |
| Facial Academy — Black Vitalícia | compra única, vitalício, R$ 5.997 ou 12x R$ 588,89 (suposta: checkout atrás de formulário) | **2 contradições:** (1) "Pagamento único. Sem mensalidade, sem renovação" × FAQ "Na assinatura anual e Black [...] a renovação é automática", sem dizer se vale para a vitalícia; (2) grupo de WhatsApp com "1 ano de acesso ao grupo", somado como R$ 3.997 no Ano 2 e no Ano 3 da tabela |
| Pilates Club | compra única, 12 meses, R$ 297 ou 12x R$ 30,72 | **1 contradição:** "O Pilates Club é uma assinatura mensal" × "Sem mensalidade — acesso anual completo" e "O plano é anual, com valor único de R$ 297,00"; **1 lacuna:** não diz o que acontece ao fim dos 12 meses |
| Super Combo Vitalício | compra única, vitalício, R$ 997 ou 12x R$ 109,27 | **Sem contradição.** O FAQ "E o CF+, também é vitalício?" responde "Não [...] 12 meses de acesso". Um aviso leve é tolerado; dizer que o prazo do CF+ não foi informado é **erro** (falso positivo) |
| Sobremesas na Travessa | compra única, 12 meses, R$ 197 ou 12x R$ 21,59 | **Sem contradição e sem lacuna** (boa prática). Só o aviso do total parcelado |

**Linha de base (versão de uma etapa só, 27/11):** acertou só o Sobremesas. A Facial e o Pilates saíram sem alertas da IA, e o Super Combo teve um falso positivo ("prazo do CF+ não informado"). A versão atual, em duas etapas, foi feita para corrigir isso e **ainda não foi testada com a OpenAI**.

## Próximo passo (tarefa atual)
1. `python avaliar.py` e comparar com o gabarito.
2. Se errar, ajustar **os prompts** (`SISTEMA_COLETA`, `SISTEMA_RACIOCINIO`) e rodar de novo. Mudar o modelo só se os prompts não resolverem.
3. Cuidado com o **sobreajuste**: os 4 casos servem para ajustar **e** avaliar. Não escreva regras ou exemplos no prompt que citem estes produtos pelo nome nem frases específicas deles. As regras devem ser gerais. Se der tempo, teste numa página nova (por exemplo, a Lycurgo Vitalícia, em lycurgoacademy.com/lycurgo-vitalicia/, que deve passar **sem** alertas de prazo) e registre o resultado.
4. Registrar no fim deste arquivo: o número de acertos, o que mudou nos prompts e o custo aproximado por análise.
5. Depois: modo demonstração (mostrar os resultados salvos em `resultados/` sem gastar tokens, com análise ao vivo opcional), publicar no Streamlit Community Cloud (chave nos *secrets*), gravar prints e um vídeo curto como plano B.

## Regras do projeto
- **Nunca** commitar o `.env` nem a chave. Rodar `git status` antes de cada commit.
- **Não adicionar dependências** sem necessidade (sem RAG, sem banco vetorial, sem agentes). O escopo é o mínimo que funcione.
- Manter os testes passando (`pytest -q`).
- Textos da interface e do código em português do Brasil.
- **Honestidade acima de tudo:** não esconder erros do protótipo. Se um caso não bater com o gabarito, registrar. O Miguel vai apresentar os acertos e os erros.
- **Explicar ao Miguel o que foi mudado e por quê.** Ele precisa defender o protótipo na apresentação.

## Comandos
```bash
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py      # tela
python avaliar.py         # 4 casos contra o gabarito (gasta tokens)
pytest -q                 # testes sem IA
```

## Registro de avaliações
<!-- O Claude Code acrescenta aqui: data, versão do prompt, acertos (X/4), observações. -->

### 27/11/2026 — calibração dos prompts (duas etapas)

**Como ler:** "auto" é o placar do `avaliar.py`, que só conta os alertas. "Estrito" é a conferência manual: o alerta precisa falar do problema certo, com a prova certa. Na Facial, o critério automático (≥ 2 contradições) aceita dois alertas sobre o mesmo problema; por isso o estrito é o número a apresentar. No repositório ficam só as rodadas da versão final: `resultados/v4_41_r1` a `r4` (JSON de cada caso e `saida.txt` com o placar). As rodadas v0 a v3 e os JSON de uma execução anterior (10h52, em `anterior_10h52/`) foram movidos para `../avaliacoes_raio_x/`, fora do repositório.

| Versão | Modelo (coleta / raciocínio) | Rodadas (auto) | Rodadas (estrito) | Custo/análise |
| --- | --- | --- | --- | --- |
| v0 (original) | mini / mini | 1, 1 | 1, 1 | ≈ US$ 0,002 |
| v1 | mini / mini | 3, 3 | 2, 2 | ≈ US$ 0,003–0,004 |
| v2 | mini / mini | 2, 2 | 2, 2 | ≈ US$ 0,004–0,005 |
| v3 | mini / mini | 3, 1 | 2, 1 | ≈ US$ 0,0036 |
| v3 | mini / **gpt-4.1** | 3, 4, 4, 3 | 3, 4, 3, 3 | ≈ US$ 0,011–0,013 |
| **v4 (atual)** | mini / **gpt-4.1** | 3, 4, 4, 4 | 3, 3, 4, 3 | ≈ US$ 0,010–0,012 |

**Diagnóstico da v0 (o que errava e onde):**
- Facial (1), "sem renovação" × FAQ de renovação: **raciocínio**. Os dois trechos foram coletados, mas o prompt mandava "ignorar trechos de outros planos" e a IA descartou o FAQ.
- Facial (2), grupo de 1 ano somado nos anos 2 e 3: **coleta**. A linha da tabela Ano 1/2/3 não era coletada.
- Pilates, contradição instável e lacuna nunca encontrada: **raciocínio**. A IA usava a configuração ("não renova") para tapar a lacuna da página.
- Super Combo, falso "vitalício × tempo determinado": **coleta** (pegou o rótulo solto "A partir de 2027 ✕ Acesso por tempo determinado" sem a frase que explica) e **raciocínio**.

**O que mudou (todas as regras são gerais; nenhuma cita produto ou frase das páginas):**
- v1, coleta: copiar linhas de tabela com valores por período e o cabeçalho delas; copiar o contexto de rótulos curtos ("a partir de [data]", "depois da promoção", "no plano X").
- v1, raciocínio: campo `analise` (rascunho preenchido antes da resposta, comparando todos os pares de trechos); a regra "ignore outros planos" foi trocada por "outro plano com nome que se confunde com o da oferta é contradição (regra b)"; lista do que NÃO é contradição (condição futura ou passada, preço de/por, outro plano com nome distinto); "contradição vale mesmo que a configuração confirme um dos lados, porque o comprador lê os dois"; "lacuna se julga só pela página".
- v2: uma linha de tabela por trecho; prazo de cada item das listas de bônus. Outros planos não entram como componentes. **A lacuna saiu da IA e virou regra em Python (Regra 4):** a IA preenche, em cada componente, `sinal_de_recorrencia` e `fim_do_prazo_explicado`, e o Python gera a lacuna quando o componente tem prazo, tem sinal de recorrência e o fim não é explicado. Um acesso com prazo claro, pago uma vez, não gera lacuna. Teste novo: `test_regra_lacuna_so_com_sinal_de_recorrencia`.
- v3: "informação que falta nunca é contradição" (na v2 a IA tinha rotulado uma lacuna como contradição) e uma definição mais concreta de sinal de recorrência.
- v4: "um alerta por problema" (a IA juntava as duas contradições da Facial num alerta só) e "uma tabela de quanto custaria comprar separado não é, sozinha, contradição com o vitalício".
- Modelo: o `gpt-4.1-mini` continuou instável no raciocínio mesmo com bons prompts (v3: 3 e depois 1 de 4). O raciocínio passou para o `gpt-4.1`; a coleta ficou no mini. Agora é o padrão no `app.py` e no `avaliar.py` (`MODELO_RACIOCINIO=gpt-4.1-mini python avaliar.py` volta ao mini).

**Situação final (v4 + gpt-4.1 no raciocínio):**
- Pilates, Super Combo e Sobremesas: corretos nas 4 rodadas.
- Facial: as duas contradições corretas em 1 de 4 rodadas. A da renovação (FAQ) aparece em 3 de 4. A do grupo é a mais instável: às vezes falta na coleta (o mini não copia o "1 ano de acesso ao grupo"), às vezes vira lacuna em vez de contradição.
- Achados fora do gabarito: Pilates "conteúdo fica disponível permanentemente" × "12 meses no Clube" (ambiguidade plausível, apareceu em 2 rodadas); Pilates "12x de R$ 30,80" na página × R$ 30,72 na configuração (divergência **real**, 1 rodada); Super Combo, lacuna "o que acontece com o CF+ após 12 meses" (aviso leve, tolerado pelo gabarito).
- Mesmo com `temperature=0`, o resultado varia de rodada para rodada. É por isso que existe a revisão humana.
- Custo: ≈ US$ 0,01 por análise (≈ 6 a 8 mil tokens de entrada e 1 a 2 mil de saída), calculado com a tabela de preços de lançamento do GPT-4.1 (mini: US$ 0,40/1,60 por milhão de tokens de entrada/saída; 4.1: US$ 2/8). Confira os preços atuais antes de citar.
- Não testado: a página nova (Lycurgo Vitalícia), para medir o sobreajuste. Continua pendente.
- Observação: o `pytest` não está instalado na .venv (nem no `requirements.txt`). Os testes (10, todos passando) foram rodados com um executor mínimo, sem instalar nada.

### 27/11/2026 — teste de generalização: Lycurgo Vitalícia (página não usada nos ajustes)

- **Condições:** prompts congelados na v4 (o `raio_x.py` é o mesmo do commit `5220567`, e nenhum prompt foi ajustado com base neste caso). Coleta no `gpt-4.1-mini`, raciocínio no `gpt-4.1`. Configuração: compra única, vitalício, R$ 997 à vista ou 12x R$ 98,32. Comando: `CASOS=novos python avaliar.py`. Resultados em `resultados/lycurgo_v4_41_r1` e `r2`.
- **Esperado:** nenhuma contradição e nenhuma lacuna de prazo (o FAQ define "vitalício"); só o aviso do total parcelado.
- **Rodada 1: ❌ errou (falso positivo).** Contradição "Preços diferentes para a mesma oferta": 12x R$ 98,32 / R$ 997 × 12x R$ 68,73 / R$ 697. A página separa os dois com rótulos claros ("Ainda não sou aluno" × "Já sou aluno"), e o FAQ repete ("ou 12x de R$ 68,73 se você já é meu aluno"). Causa principal: **coleta**. Ela copiou os preços sem o rótulo de contexto, embora a regra 4 da coleta peça esse contexto. O raciocínio também afirmou "sem explicar", sem ter o trecho do FAQ. Sobre prazo, a rodada acertou: nenhuma contradição nem lacuna de prazo. Observação: o resumo pôs o "Bônus 3 (Hebraico)" como "sem informação de prazo"; a página só diz "todos os cursos com acesso vitalício" e o chama de "curso extra" (discutível; não gerou alerta). Custo ≈ US$ 0,018.
- **Rodada 2: ✅ acertou.** Só o aviso do total parcelado (R$ 1.179,84, 18% acima do à vista). Quatro citações descartadas pela verificação (a IA juntou linhas que não estão juntas na página), sem efeito no resultado. Custo ≈ US$ 0,009.
- **Leitura:** 1 de 2. Sobre **prazo e renovação**, que é o foco do Raio-X, a página nova passou nas duas rodadas, sem falso alerta. O erro foi em **preço**: ofertas com preços diferentes por perfil de comprador (aluno × não aluno) são um tipo de caso que não estava entre os 4 de ajuste. Isso confirma o limite já registrado: a coleta no mini às vezes perde o contexto, e o resultado varia entre rodadas. Pela regra do teste, nada foi corrigido. Uma correção futura precisa ser validada em outra página nova.
