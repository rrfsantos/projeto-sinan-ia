# Projeto final de IA — discriminação de óbito por dengue (SINAN 2023–2025)

Código e notebooks do artigo *Discriminação de óbitos por dengue com dados do SINAN: contribuição dos atributos clínicos, calibração e
vazamento de informação* (projeto final da
disciplina de Inteligência Artificial, entrega em 11/12/2026). Protocolo: código modular, testes
automatizados, 5 sementes, controles, comparação de modelos com orçamento igual, seleção só na validação,
teste reservado e resultados rastreáveis.

## Situação final (congelada)

| Item | Valor |
|---|---|
| Experimento | `8d1f02f96585` (código `VERSAO_CODIGO` 1.4.0; núcleo idêntico em todas as versões publicadas desde então) |
| Seleção congelada | 12/11/2026, 17:26 (UTC); modelo principal: *gradient boosting* com B1 |
| Acessos ao teste | 2, ambos depois do congelamento (17:31 e 21:10 de 12/11; o segundo por reexecução após falha na tabela de subgrupos) |
| Auditoria | notebook 06: cinco verificações aprovadas (código, Parquet, datas dos modelos, acessos ao teste, pasta do experimento) |
| Testes automatizados | 79 aprovados (`pytest -q tests/`, 08/12/2026) |
| Ambiente | Python 3.13, versões exatas em `requirements-lock.txt` |
| Tag de entrega | `entrega-final` |

Resultados principais no teste (918 óbitos; prevalência real de 0,133%): AUC-ROC de 0,870 (IC 95%: 0,857 a
0,882) do modelo principal; ganho de 0,085 (IC 95%: 0,073 a 0,097) sobre o modelo só com dados demográficos
(B0); no limiar de 80% de sensibilidade fixado na validação, VPP de 0,50% e cerca de 200 alertas por óbito
detectado; B2 (com sinais de alarme) com AUC-ROC de 0,959, explicada por vazamento de informação.
Todos os números do artigo foram conferidos contra as tabelas gravadas em 08/12/2026.

**Os microdados, o Parquet e a pasta `resultados/` não estão no repositório** (ficam no Google Drive do
projeto, por desenho): os dados são públicos e baixados pelo próprio código, e os resultados são gerados pelos
notebooks.

## Pergunta de pesquisa

Qual a capacidade de modelos de aprendizado de máquina de **discriminar óbito pelo agravo de cura entre
notificações de dengue confirmadas e com evolução conhecida** (SINAN 2023–2025)? O estudo é retrospectivo:
a coorte é definida por informações do encerramento (`CLASSI_FIN`, `EVOLUCAO`), não equivale à população que
chega a um serviço com suspeita de dengue, e os resultados não demonstram predição precoce no atendimento.

## Hipóteses

| | Pergunta | Onde |
|---|---|---|
| **H1** | Sintomas e comorbidades (B1) melhoram a discriminação em relação à demografia (B0)? Contraste: B1 − B0 | 02 |
| **H2** | A ausência de preenchimento carrega informação sobre o desfecho? (moda × indicadores × só ausência) | 03 |
| **H3a** | Treinar em amostra enriquecida descalibra o risco? Nos **quatro modelos**: bruta × corrigida pela prevalência × isotônica. Quanto o VPP real difere do VPP na amostra? | 05 |
| **H3b** | A razão curas:óbito do treino (1:1, 1:10, 1:50; amostras aninhadas, hiperparâmetros fixos) muda a AUC e a calibração? | 04 (validação), 05 (teste) |
| **H4** | Com orçamento igual, há diferença consistente entre logística, Random Forest, gradient boosting e MLP? | 04 |

Controles: rótulos embaralhados (vazamento), só idade (linha de base mínima), só ausência (viés de registro).

**B2 é retrospectivo e contaminado.** Pelo dicionário (campo 68), os `ALRM_*` só são habilitados quando
`CLASSI_FIN` = 11 ou 12, então revelam a classificação final. B2 (= B1 + sinais de alarme) é treinado e
reportado à parte, como demonstração do efeito de informação posterior, sem entrar em nenhum contraste
preditivo. O notebook 01 (seção 8) documenta isso com a ausência de cada campo por `CLASSI_FIN`.

**Auditorias do notebook 01:** fluxograma de exclusões, desfecho por ano, ausência por classificação final e
comparação incluídos × excluídos (idade, sexo, comorbidades, ano, preenchimento).

**Métricas:** AUC, PR-AUC (comparada à prevalência), Brier, ECE, calibration-in-the-large, inclinação de
calibração; no limiar fixado na validação, sensibilidade, especificidade, VPP e alertas por 1.000
notificações; desempenho por sexo, faixa etária e trimestre de 2025.

**Limitações de desenho declaradas:** B1 é o que *pode* estar disponível no atendimento (a ficha não registra
quando cada sintoma foi anotado); as 5 sementes variam inicialização e busca, não a amostra de curas; não há
identificador de paciente para checar duplicidades; o dicionário é de 2015 e os dados trazem códigos não
documentados (`EVOLUCAO=0`, `CLASSI_FIN=8`), que são excluídos; `NDUPLIC_N` está vazio em 98% dos registros.
Versões das bibliotecas ficam registradas em `resultados/<experimento>/config.json` e em `requirements-lock.txt`.

## Ordem de execução

1. `pip install -r requirements.txt`
2. Os dados são **baixados automaticamente** na primeira execução (ver abaixo). Para testar sem dados
   reais: `USAR_BASE_SINTETICA = True` em `config_projeto.py` (gera um arquivo sintético por ano).
3. Rode `01_dados` → `02_h1_conjuntos` → `03_h2_ausencia_controles` → `04_h4_modelos` → `05_avaliacao_final`
   → `06_auditoria_integridade` (somente leitura e verificado: procedência do código, Parquet, datas de
   gravação dos modelos, acessos ao teste, datas da coorte, resultados por hipótese, versões observadas).
   Opcional: `07_explicabilidade` (SHAP exato do modelo principal nas 5 sementes, só na validação, somente
   leitura; saídas em `explicabilidade/<experimento>/`).
   Opcional: `08_sensibilidade_kfold` (hiperparâmetros do modelo principal escolhidos por k-fold no treino,
   comparados com a escolha na validação; somente leitura, sem teste; saídas em `sensibilidade_kfold/<experimento>/`).
   Opcional: `09_atributos_extras` (triagem de vazamento de campos fora do B1 — intervalo até a notificação,
   região, zona, raça/cor, escolaridade — com critérios fixados antes, e bloco B1+ comparado ao B1 só na
   validação; exploratório, somente leitura, sem teste; saídas em `atributos_extras/<experimento>/`).
   Depois do 05: `10_figuras_artigo` (figuras finais do artigo em PDF e PNG a partir das tabelas do 05 —
   AUC por bloco, contrastes pareados com IC e subgrupos; somente leitura, sem teste; saídas em
   `artigo/figuras/<experimento>/`).
   Exploratórios para o artigo (somente leitura, sem teste): `11_mapa_vazamento` (triagem de ausência em
   todos os campos da ficha, período de treino; saídas em `mapa_vazamento/<experimento>/`),
   `12_decisao_limiares` (sensibilidade do limiar de operação, curva de decisão e tabela dos limiares do
   projeto, na validação; saídas em `limiares_decisao/<experimento>/`) e `13_carga_epidemica` (volume semanal
   × qualidade da notificação no treino e desempenho por carga na validação; saídas em `carga_epidemica/<experimento>/`).
4. Testes isolados: `pytest -q tests/` (79 testes; cada notebook roda o seu grupo: `dados`, `modelos`, `avaliacao`).

## Para avaliar: comece pelo `00_demonstracao`

`00_demonstracao.ipynb` roda em 10 a 15 minutos no Colab, com os **dados reais** (base em Parquet do Drive) e
sem abrir o teste: testes automatizados → reconstrução da coorte e do fluxograma → partição e amostragem
idênticas às congeladas → busca de hiperparâmetros do modelo principal com a mesma AUC de validação →
tabelas e figuras do teste lidas do experimento. Os notebooks 01 a 13 ficam na pasta já executados.
**O 05 não deve ser reexecutado**: abriria o teste pela terceira vez.

### Seção do artigo → notebook

| Seção do artigo | Conteúdo | Notebook | Tabela ou figura |
|---|---|---|---|
| Base de Dados | coleta (download, SHA-256), coorte, fluxograma (Figura 1), variáveis e ausência por classe (Tabela 2) | 01 | `01_fluxograma`, `01_ausencia_por_classificacao_final` |
| Modelo e Métodos: partição, amostragem e modelos | partição temporal, amostragem 1:10 com pesos, modelos, busca e hiperparâmetros (Tabela 4) | 01, 02–04 | `01_resumo_particoes`, `04_h4_validacao_custo` |
| Modelo e Métodos: hipóteses, métricas e protocolo | seleção congelada, limiar, acessos ao teste, auditoria | 04, 06 | `selecao_congelada.json`, `acessos_teste.log` |
| Modelo e Métodos: análises exploratórias | SHAP, k-fold, triagem de atributos extras (B1+) | 07, 08, 09 | `explicabilidade/`, `sensibilidade_kfold/`, `atributos_extras/` |
| Resultados: H1, H2, H4 e controles (Tabela 3) | AUC-ROC no teste e contrastes com IC | 05, 10 | `05_teste_auc_ic_contrastes`, `05_teste_resumo_sementes`, `05_controle_rotulos_embaralhados` |
| Resultados: H3 | calibração, VPP, alertas por óbito, razões de amostragem | 05, 04 | `05_h3a_calibracao_modelos`, `05_h3b_razoes_teste` |
| Resultados: limiar de operação e subgrupos | idade, sexo, trimestre; sensibilidade do limiar e curva de decisão | 05, 12 | `05_subgrupos_modelo_principal`, `01_sensibilidade_limiar`, `02_curva_decisao_por_1000` |
| Resultados: análises exploratórias | SHAP, k-fold, B1+ | 07, 08, 09 | `01_importancia_global`, `02_comparacao_escolhas`, `07_bootstrap_b1mais_menos_b1` |
| Discussão e Limitações (Tabela 5) | mapa de vazamento, limiares do projeto, carga epidêmica | 11, 12, 13 | `mapa_vazamento/`, `05_tabela_limiares_projeto`, `carga_epidemica/` |

A pasta `artigo/` guarda materiais de apoio do texto (itens TRIPOD+AI, tabela de decisões e limitações,
fluxograma em TikZ, Métodos e a lista de referências com DOI). O texto completo do artigo fica no Overleaf;
os PDFs das referências ficam fora do repositório (direitos autorais).

## Onde rodar

Os notebooks procuram a pasta do projeto sozinhos (pasta atual, pastas acima e, no Colab, o Google Drive)
e entram nela. O que importa é **manter a pasta `projeto_sinan_ia` inteira**: notebooks, `sinan_ia.py`,
`config_projeto.py` e `tests/` juntos.

- **Jupyter / VS Code:** descompacte o zip e abra os notebooks de dentro de `projeto_sinan_ia`.
- **Colab:** a pasta fica em `MeuDrive/projeto_sinan_ia`. Cada notebook roda num ambiente próprio, então
  cada um monta o Drive na primeira célula (o Colab pede autorização). `00_colab.ipynb` é uma verificação
  opcional; depois rode 01 → 05. Use ambiente de CPU.

  Os dados baixados e os resultados ficam no Drive, então sobrevivem ao fim da sessão do Colab.

## Garantias do protocolo

- **Configuração única.** Os notebooks não redefinem parâmetros. O identificador do experimento é o hash de
  configuração + impressão digital do arquivo + versão do código + implementação do gradient boosting.
  Mudar qualquer item cria outra pasta em `resultados/`; resultados de configurações diferentes nunca se misturam.
- **Procedência do código.** `proveniencia/` guarda cópias exatas do `sinan_ia.py` de cada commit publicado.
  O notebook 06 localiza a cópia cujo SHA-256 é o registrado no experimento e compara, definição por
  definição (sem executar), com o código atual: núcleo, métricas ou infraestrutura, e mostra as diferenças.
  Conferível no GitHub: `git show <commit>:sinan_ia.py | sha256sum`.
- **Código verificado.** Cada experimento grava o SHA-256 do `sinan_ia.py` e duas assinaturas: o **núcleo**
  (coorte, amostras, modelos, seleção) e as **métricas**. Ao reabrir o experimento, núcleo diferente = erro
  (resultados não reprodutíveis); só métricas diferentes = aviso. Experimentos anteriores a esse registro são
  conferidos pela tabela `VERSOES_CONHECIDAS`. O núcleo é idêntico em todas as versões publicadas desde a 1.4.0.
- **Artefatos verificados.** Cada artefato tem SHA-256 no `manifesto.json` e é conferido na leitura.
- **Teste reservado até o congelamento.** Reexecutar o 05 gera novo registro em `acessos_teste.log` (com a
  assinatura do código), sem mudar modelos ou seleção; o 06 lista os acessos para o relatório.
- **Teste reservado.** `carregar_particao(reg, "teste")` só funciona depois de `04` congelar a seleção
  (`selecao_congelada.json`: modelo principal, condições, contrastes, regra de limiar). Acessos ficam em `acessos_teste.log`.
- **Partição** por data de 1os sintomas: **treino = 2023 + 2024**; **2025 sorteado 50/50, estratificado
  por óbito, em validação e teste** (`cortes_temporais=("2025-01-01",)`). Validação e teste ficam numa
  temporada que o modelo nunca viu; o sorteio é reprodutível (`semente_amostragem`).
- **Vários arquivos:** os anos são lidos e concatenados numa conversão única; a coluna `ARQUIVO` permite
  auditar o desfecho por ano (2025 pode ter mais `EVOLUCAO` 9/4/ausente, ainda em encerramento).
- **Sementes separadas:** amostragem (`semente_amostragem`) × inicialização/busca (`sementes_modelo`).
- **Orçamento × custo efetivo:** registra nº de configurações, segundos e iterações/árvores de fato usadas.
- **Estatística:** com 5 sementes, o menor p bilateral exato de Wilcoxon é 0,0625; reportamos efeito,
  consistência entre sementes e IC 95% por bootstrap pareado no teste.
- **Sem vazamento:** lista fechada de atributos; `GRAV_*`, `DT_OBITO`, `CLASSI_FIN`, hospitalização e exames
  nunca são lidos como atributo (testado).

## Desbalanceamento

A prevalência real de óbito é ≈ 0,1%. O treino usa todos os óbitos e 10 curas por óbito; validação e teste
usam todos os óbitos e até 200 mil curas com pesos que restauram a prevalência real. Não há SMOTE nem
`class_weight`: essas correções pioram a calibração sem ganho de AUC (van den Goorbergh et al., JAMIA 2022),
e sem elas a correção de prevalência é exata. A H3b testa diretamente o efeito da razão do treino.
Acurácia não é reportada; a PR-AUC deve ser comparada com a prevalência (valor do acaso).

## Dados

### Download
`config_projeto.py` chama `baixar_sinan_dengue(ANOS)`, que busca no portal de dados abertos do Ministério da Saúde:

    https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINAN/Dengue/csv/DENGBR{23,24,25}.csv.zip

- Salva em `dados_brutos/` e **não baixa de novo** se o arquivo já existe.
- Baixa para `.part`, confere tamanho e integridade do zip, e só então renomeia; tenta 3 vezes.
- Registra URL, data de acesso, tamanho e SHA-256 em `dados_brutos/downloads.json` (cite no relatório).
- O `.csv.zip` é lido direto, sem descompactar; a codificação (UTF-8 ou latin1) é detectada.
- `ATUALIZAR_DOWNLOAD = True` baixa de novo (o arquivo de 2025 pode ser atualizado pelo Ministério);
  como o conteúdo muda, o experimento recebe outro identificador.
- Se o download falhar (rede da universidade, proxy), baixe pelo navegador e salve os `.csv.zip` em
  `dados_brutos/` com o mesmo nome: o código usa o que já estiver lá.

### Conteúdo

- Período: 2023, 2024 e 2025 (um arquivo por ano).
- Coorte: `CLASSI_FIN` 10–12 (somente dengue; chikungunya fica de fora). Alvo: `EVOLUCAO` 2 (óbito pelo agravo) × 1 (cura).
- Idade (`NU_IDADE_N`, codificação SINAN 4xxx decodificada) e sexo (`CS_SEXO`) vêm da seção de notificação,
  que **não está** no dicionário `DENGON_DIC_DADOS.pdf`: confira se existem no arquivo real (o 01 avisa).
- Nomes com acento do dicionário (`PETÉQUIA_N`, `ÁCIDO_PEPT`) são normalizados.
- Base anterior a 2014 usa outra classificação (1–4); o 01 emite alerta.

## Sensibilidade

Opções previstas no código, **não executadas** neste trabalho (declarado nas limitações do artigo):

- `evolucao4_como_obito=True` (óbitos em investigação como óbito) → novo experimento.
- `agravo="chikungunya"` → experimento separado.

## Tempo esperado

Na base sintética (3 arquivos, 400 mil linhas) os 5 notebooks rodam em ~6 min. Na base real, o mais lento é o
04: Random Forest com 8 configurações × 5 sementes e, na H3b, o treino 1:50 (≈ 385 mil linhas). Se o tempo
apertar, retire modelos de `MODELOS_RAZAO` no 04 **antes** de congelar a seleção. Na base real o gargalo é a conversão
inicial do DBF (uma vez só) e o Random Forest/MLP com até 200 mil linhas de treino.

> Prova de conceito acadêmica, não escore clínico. Não publicar dados de linha nem identificadores.
> `resultados/`, `cache/` e `dados_sinteticos/` não devem ir para repositório público.

## Licença

- **Código** (`sinan_ia.py`, `config_projeto.py`, `tests/` e o código dos notebooks): licença MIT, no arquivo
  [`LICENSE`](LICENSE).
- **Textos, figuras e resultados agregados** (`artigo/`, `proveniencia/`, este README e as saídas dos notebooks):
  Creative Commons Atribuição 4.0 Internacional ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.pt-br)).
- **Dados:** os microdados do SINAN não fazem parte do repositório. São obtidos no DATASUS e seguem as condições de
  uso dessa fonte; a licença acima não se estende a eles.

Autores: Renata Santos, Mateus Rangel e Antonio Augusto Fernandes (UNIRIO, 2026). A licença foi acrescentada em
09/12/2026, depois da tag de entrega `entrega-final`; o código e os resultados são os mesmos dessa tag.
