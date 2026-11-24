# Lista TRIPOD+AI — artigo SINAN (óbito por dengue)

Referência: Collins et al., *BMJ* 2024;385:e078378 (27 itens; versão de 11/01/2024). O estudo **desenvolve** modelos
e os **avalia** numa validação interna temporal (treino 2023–2024; validação e teste em 2025), então valem os
itens marcados D e E.

Situação em 24/11/2026, depois de escritas a Introdução, os Trabalhos Relacionados e os Métodos. A coluna
"Onde" indica a seção do artigo, ou o repositório quando o espaço (15 páginas) não comporta o item.

| Situação | Itens |
|---|---|
| ✅ Atendido | 19 |
| ◐ Parcial (falta uma frase, um número ou uma tabela) | 17 |
| ⬜ Falta | 10 |
| — Não se aplica (dizer no texto por quê) | 6 |
| **Total de itens e subitens** | **52** |

Legenda: ✅ atendido · ◐ parcial · ⬜ falta · — não se aplica.

## Título e resumo

| Item | Pede | Situação | Onde / o que falta |
|---|---|---|---|
| 1 | Identificar o estudo como desenvolvimento/avaliação de modelo, a população e o desfecho | ◐ | Conferir se o título diz "casos confirmados de dengue", "óbito" e "modelos de predição/discriminação" |
| 2 | Resumo conforme o TRIPOD+AI for Abstracts | ⬜ | Resumo/abstract ainda não escrito |

## Introdução

| Item | Pede | Situação | Onde / o que falta |
|---|---|---|---|
| 3a | Contexto de saúde, se é diagnóstico ou prognóstico, justificativa, modelos existentes | ◐ | Intro e Trabalhos Relacionados cobrem contexto e modelos anteriores. **Falta dizer que é prognóstico** (desfecho futuro a partir da notificação) |
| 3b | População-alvo, finalidade no fluxo de cuidado, usuários | ✅ | Intro: análise retrospectiva, não ferramenta clínica; população = casos confirmados com evolução conhecida |
| 3c | Desigualdades de saúde conhecidas entre grupos sociodemográficos | ⬜ | Uma frase: letalidade maior em idosos e diferenças regionais. Raça/cor e escolaridade ficaram fora por ausência diferencial (notebook 09) |
| 4 | Objetivos, incluindo se é desenvolvimento, validação ou ambos | ✅ | Intro: pergunta de pesquisa e H1–H4 |

## Métodos

| Item | Pede | Situação | Onde / o que falta |
|---|---|---|---|
| 5a | Fontes de dados de desenvolvimento e avaliação | ✅ | Métodos 3.1: microdados abertos do SINAN, mesma fonte para as duas etapas |
| 5b | Datas de coleta, inclusão e seguimento | ◐ | Anos 2023–2025 presentes. **Falta a data exata do download** (`dados_brutos/downloads.json`); o seguimento vai até o encerramento da ficha |
| 6a | Cenário, número e localização dos centros | ◐ | Acrescentar: todas as unidades notificantes do país, notificação compulsória |
| 6b | Critérios de elegibilidade | ✅ | Métodos 3.1: `CLASSI_FIN` 10–12, `EVOLUCAO` 1 ou 2, exclusões com números |
| 6c | Tratamentos e como foram tratados | ✅ | Métodos 3.1: hospitalização e dados da investigação nunca entram como atributo |
| 7 | Pré-processamento e checagens de qualidade | ◐ | Codificação descrita. **Falta citar a auditoria de datas** (1os sintomas fora do ano do arquivo) e a checagem de duplicidades do notebook 06 |
| 8a | Definição do desfecho, horizonte, momento da medição | ◐ | Definição presente. **Falta o horizonte**: evolução registrada no encerramento, sem prazo fixo |
| 8b | Qualificação dos avaliadores, se o desfecho for subjetivo | — | Registro administrativo da vigilância; dizer numa frase |
| 8c | Cegamento da avaliação do desfecho | — | Não houve cegamento; o desfecho é registrado pela investigação |
| 9a | Como os preditores iniciais foram escolhidos | ✅ | Métodos 3.1: blocos pela etapa da ficha; extras pela triagem (3.4) |
| 9b | Definição dos preditores e momento da medição | ✅ | Métodos 3.1 (B0, B1, B2 e etapa de preenchimento); lista completa no repositório |
| 9c | Avaliadores de preditores subjetivos | — | Preenchimento pelo profissional notificante, sem avaliação central |
| 10 | Tamanho da amostra e por que foi suficiente | ◐ | Números presentes (7.544 óbitos no treino, 918 em validação e teste). **Falta a justificativa**: uso de todos os óbitos disponíveis; precisão obtida (IC da AUC de ±0,013) |
| 11 | Dados ausentes | ✅ | Métodos 3.1–3.2: códigos ignorados → ausente; moda/mediana × indicadores (H2) |
| 12a | Partição dos dados | ✅ | Métodos 3.2: partição temporal e sorteio estratificado em 2025 |
| 12b | Tratamento dos preditores (forma funcional, escala) | ◐ | Imputação descrita. **Falta**: idade contínua em anos; padronização (`StandardScaler`) na logística e no MLP |
| 12c | Tipo de modelo, etapas de construção, ajuste, validação interna | ✅ | Métodos 3.2: 4 famílias, orçamento de 8, 5 sementes, regra de escolha |
| 12d | Heterogeneidade entre clusters | — | Não modelada (UF/região); citar como limitação |
| 12e | Medidas de desempenho e comparações | ✅ | Métodos 3.3 |
| 12f | Atualização do modelo (recalibração) | ✅ | H3a: correção de *prior* e isotônica na validação |
| 12g | Como as previsões foram calculadas na avaliação | ✅ | Métodos 3.3: previsão média das 5 sementes |
| 13 | Desbalanceamento de classes e recalibração | ✅ | Métodos 3.2: 1:10 com pesos, sem SMOTE, correção de Elkan; H3b |
| 14 | Abordagem de equidade (*fairness*) | ◐ | Subgrupos por idade e sexo. **Falta uma frase** dizendo que equidade foi avaliada por desempenho e calibração nesses subgrupos e por que raça/cor não entrou |
| 15 | Saída do modelo e limiar | ◐ | Probabilidade e limiar de 80% de sensibilidade fixado na validação. **Falta justificar os 80%** |
| 16 | Diferenças entre dados de desenvolvimento e avaliação | ◐ | Partição temporal descrita. **Falta comentar**: 2025 é pós-epidemia, com prevalência e número de óbitos diferentes |
| 17 | Aprovação ética | ⬜ | Dados públicos e anonimizados: dispensa de apreciação pelo CEP (Res. CNS 510/2016, art. 1º) |

## Ciência aberta

| Item | Pede | Situação | Onde / o que falta |
|---|---|---|---|
| 18a | Financiamento | ⬜ | Declarar (ou "sem financiamento específico") |
| 18b | Conflitos de interesse | ⬜ | Declarar |
| 18c | Protocolo | ◐ | Sem protocolo publicado. Hipóteses, contrastes e limiar foram congelados antes do teste (`selecao_congelada.json`): dizer isso |
| 18d | Registro | ⬜ | "Estudo não registrado" |
| 18e | Disponibilidade dos dados | ✅ | Microdados abertos do Ministério da Saúde |
| 18f | Disponibilidade do código | ◐ | O repositório `projeto-sinan-ia` é privado. **Decidir**: tornar público com tag congelada (E5) ou "disponível mediante solicitação". Se a submissão for anônima, usar link anonimizado |
| 19 | Participação de pacientes e público | ⬜ | "Não houve participação de pacientes ou do público" |

## Resultados

| Item | Pede | Situação | Onde / o que falta |
|---|---|---|---|
| 20a | Fluxo de participantes, com e sem desfecho | ✅ | Métodos 3.1 (exclusões); fluxograma no notebook 01 |
| 20b | Características gerais e por fonte | ◐ | Tabela 1 (óbitos × curas: idade, sexo, sintomas, comorbidades) ainda não feita |
| 20c | Comparar preditores e desfecho entre desenvolvimento e avaliação | ◐ | Comparar prevalência, idade e principais preditores entre 2023–24 e 2025 (pode entrar na Tabela 1) |
| 21 | Participantes e eventos em cada análise | ✅ | Métodos 3.2: óbitos e curas por partição |
| 22 | Modelo completo e acesso | ◐ | GB não é apresentável por coeficientes. Dizer onde estão os artefatos (repositório, sem microdados) |
| 23a | Desempenho com IC, inclusive subgrupos | ✅ | Figuras 1 e 2 prontas (notebook 10) (`fig:auc`, `fig:subgrupos`) e tabela de H3 |
| 23b | Heterogeneidade entre clusters | — | Não estimada (ver 12d) |
| 24 | Resultado da atualização do modelo | ◐ | Números prontos (05_h3a_calibracao_modelos); falta montar a tabela de H3a (bruta, corrigida, isotônica) |

## Discussão

| Item | Pede | Situação | Onde / o que falta |
|---|---|---|---|
| 25 | Interpretação, inclusive equidade, frente aos objetivos e estudos anteriores | ⬜ | Discussão ainda não escrita |
| 26 | Limitações | ⬜ | Coorte definida no encerramento; B2/vazamento; dois acessos ao teste; poucos óbitos em 2025T3–T4; sem clusters |
| 27a | Como lidar com dados de entrada ruins ou ausentes | ✅ | Indicadores de ausência (H2); retomar numa frase na Discussão |
| 27b | Interação do usuário e conhecimento exigido | — | Não é ferramenta de uso clínico (Intro); dizer na Discussão |
| 27c | Próximos passos de pesquisa | ⬜ | Validação prospectiva; marcar no SINAN a etapa de preenchimento de cada campo (ângulo SBSI) |

## Onde cada pendência entra

- **Métodos (5 frases curtas):** prognóstico (3a, ou na Intro); data do download (5b); unidades notificantes do país (6a); auditoria de datas (7); horizonte do desfecho (8a); justificativa do tamanho (10); idade contínua e padronização (12b); critério de equidade (14); por que 80% (15); diferenças entre 2023–24 e 2025 (16).
- **Intro:** uma frase sobre desigualdades (3c).
- **Fim dos Métodos ou rodapé:** ética (17), protocolo congelado (18c), registro (18d), código (18f), participação do público (19).
- **Agradecimentos/declarações:** financiamento (18a), conflitos (18b).
- **Resultados:** Tabela 1 com a comparação entre os períodos (20b, 20c) e a localização dos artefatos (22).
- **Discussão e Conclusão:** 25, 26, 27a–c.
- **Resumo:** item 2.
