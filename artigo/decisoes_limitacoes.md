# Decisões de desenho e limitações conhecidas (E1)

Experimento `8d1f02f96585` (código v1.4.0). Todos os números vêm dos notebooks executados e das tabelas do
experimento; a coluna "Evidência" diz de onde. "Val" = validação (metade de 2025); "teste" = a outra metade,
aberta depois do congelamento da seleção.

## Tabela completa (para o grupo e para a defesa)

| # | Tema | Decisão | Por quê | Limitação que sobra | Quanto pesa (evidência) |
|---|---|---|---|---|---|
| 1 | Pergunta | Discriminação **retrospectiva** de óbito × cura entre casos confirmados e encerrados | `CLASSI_FIN` e `EVOLUCAO` só existem no encerramento; não há como saber o que estava disponível no atendimento | O resultado não é desempenho de predição precoce nem de escore clínico | Declarado no texto; nenhum número do artigo é apresentado como uso clínico |
| 2 | B1 (atributos do atendimento) | Idade, sexo, gestante, 14 sintomas e 7 comorbidades, campos obrigatórios da notificação | São os campos que **podem** estar disponíveis no primeiro atendimento | A ficha não registra **quando** cada campo foi anotado; B1 é o que pode estar disponível, não o que estava | Os 24 campos do B0/B1 não mostram vazamento pela ausência (mapa de 121 campos, nb11): sintomas e comorbidades com ≈ 0% de ausência; gestante 8,5% de ausência, diferença óbito × cura de 4,3 pp (abaixo do limite de 5 pp) |
| 3 | B2 (sinais de alarme) | B2 = B1 + `ALRM_*`, só como **controle de vazamento**, fora dos contrastes | O dicionário (campo 68) desabilita `ALRM_*` quando `CLASSI_FIN` não é 11/12: a presença do campo revela a classificação final | O B2 não é limite superior nem comparação justa | `ALRM_*`: diferença de ausência entre classificações ≈ 95 pp e entre óbito e cura ≈ 67 pp (nb11); AUC de teste 0,959 contra 0,870 do B1 (nb05) |
| 4 | Seleção de hiperparâmetros e de modelo | Busca aleatória com orçamento igual (8 configurações por modelo e semente), escolha **só na validação** de 2025, regra de simplicidade (tolerância 0,005; logística < GB < RF < MLP), teste aberto depois do congelamento | Evitar escolher olhando o teste; dar a todos os modelos o mesmo custo de busca | Escolher na mesma validação que reporta o desempenho infla a AUC de validação; o modelo escolhido na validação não é necessariamente o melhor no teste | Otimismo da seleção: 0,0005 em média e 0,0013 no máximo (k-fold no treino × validação, nb08). GB escolhido por ter a maior AUC de validação (0,8787 × MLP 0,8751); no teste, MLP 0,871 × GB 0,870, diferença dentro do IC. A escolha só mudaria com tolerância ≥ 0,0135 (nb12) |
| 5 | Sementes | 5 sementes de modelo (0 a 4); semente de amostragem fixa (2026), separada | Medir a variação por inicialização e busca sem misturar com a amostra | As 5 sementes **não** variam a amostra de curas do treino nem a partição: não são 5 estudos independentes; com 5 sementes o menor p exato de Wilcoxon é 0,0625, por isso reportamos efeito, IC e consistência | DP da AUC de validação entre sementes: 0,0002 a 0,0008 (nb04). A variação da amostra é avaliada à parte em H3b (1:1, 1:10, 1:50): AUC de validação do GB entre 0,8774 e 0,8790 (nb04) |
| 6 | Duplicidades | Nenhuma deduplicação | Os microdados públicos não têm identificador do paciente | Notificações repetidas do mesmo episódio não podem ser removidas; se uma cair na validação e outra no teste (sorteio dentro de 2025), o teste fica levemente otimista | `NDUPLIC_N` (marca de duplicidade do SINAN) está ≈ 98% vazio (nb11), então não serve para conferir. A partição temporal limita o problema à fronteira 2024/2025 e ao sorteio dentro de 2025 |
| 7 | Coorte e desfecho | `CLASSI_FIN` 10–12 e `EVOLUCAO` 1 (cura) ou 2 (óbito pelo agravo); exclui 3 (outras causas), 4 (em investigação), 9, 0 e ausente | Desfecho definido e atribuível à dengue | Casos sem desfecho podem ser diferentes dos incluídos (viés de seleção) | 896.081 excluídos por evolução 9/0/ausente: idade média 36,3 × 36,2 dos incluídos, diabetes 4,7% × 4,4% (nb01, seção 9), então parecidos. Os 332 em investigação (idade 59,1, hipertensão 39%) lembram óbitos; a sensibilidade com eles contados como óbito está prevista no código (`evolucao4_como_obito`) e **não foi executada**: mudaria a coorte, criaria outro experimento e exigiria abrir um novo teste depois do congelamento; são 332 casos contra 9.380 óbitos (3,5%), então o efeito esperado é pequeno (decisão do grupo, 25/11) |
| 8 | Dicionário × dados | Códigos fora do dicionário de 2015 (`EVOLUCAO=0`, `CLASSI_FIN=8` e 0) são excluídos | Não há definição oficial para eles | Pode haver casos válidos entre os excluídos | `CLASSI_FIN=8`: 908.443 notificações, todas fora da coorte; `EVOLUCAO=0`: 14.907 (nb01) |
| 9 | Partição temporal | Treino: primeiros sintomas antes de 01/01/2025 (2023–2024); 2025 sorteado 50/50, estratificado por óbito, em validação e teste | Avaliar numa temporada que o modelo não viu | O teste mede uma temporada nova, não variações dentro de 2025; 2024 domina o treino | Treino: 1.426.773 notificações de 2023 e 7.441.132 de 2024 na coorte (nb11). AUC de validação por tercil de carga semanal 0,863–0,883 (nb13) |
| 10 | Desbalanceamento | Todos os óbitos e 10 curas por óbito no treino, com pesos; probabilidades corrigidas para a prevalência real (Elkan); sem SMOTE nem pesos de classe | Treino viável com ≈ 0,1% de óbitos sem distorcer a calibração | O VPP fica baixo mesmo com AUC alta | Na meta de 80% de sensibilidade (fixada na validação): sensibilidade 78% e VPP 0,5% no teste, ≈ 200 alertas por óbito (nb05); na validação, 194 (nb12) |
| 11 | Acesso ao teste | Teste aberto só depois do congelamento | Proteger a estimativa final | O teste foi aberto **duas** vezes: a segunda por reexecução após falha na tabela de subgrupos | As duas aberturas são posteriores ao congelamento; a correção foi só de relatório e o núcleo do código não mudou (auditoria do nb06; procedência registrada) |

## Versão compacta para o artigo (Discussão, subseção Limitações)

Sugestão de tabela única com as linhas 2 a 7, que são as que a tarefa pede e as que a banca deve perguntar.
As linhas 1, 8, 9, 10 e 11 cabem em texto corrido ou já estão nos Métodos.

```latex
\begin{table}[ht]
\centering
\caption{Decisões de desenho, limitação que sobra e quanto ela pesa.}
\label{tab:limitacoes}
\small
\begin{tabular}{p{2.1cm}p{4.6cm}p{6.3cm}}
\hline
\textbf{Tema} & \textbf{Limitação} & \textbf{Quanto pesa} \\
\hline
B1 & A ficha não registra quando cada campo foi anotado & Os 24 campos de B0/B1 sem vazamento pela ausência (diferença óbito $\times$ cura $\leq$ 4,3 pp) \\
B2 & \texttt{ALRM\_*} só existem para \texttt{CLASSI\_FIN} 11/12 & Ausência difere 67 pp entre óbito e cura; AUC 0,959 contra 0,870 do B1; fora dos contrastes \\
Seleção & Escolha e relato na mesma validação & Otimismo $\leq$ 0,0013 de AUC; escolha estável até tolerância 0,0135 \\
Sementes & Não variam a amostra nem a partição & DP entre sementes $\leq$ 0,0008; razão 1:1 a 1:50 muda a AUC em $\leq$ 0,005 \\
Duplicidades & Sem identificador do paciente & \texttt{NDUPLIC\_N} 98\% vazio; partição temporal limita o efeito \\
Exclusões & 896 mil casos sem desfecho excluídos & Idade e comorbidades iguais às dos incluídos (36,3 $\times$ 36,2 anos) \\
Em investigação & 332 casos excluídos; sensibilidade prevista e não executada (exigiria novo teste) & 3,5\% do número de óbitos \\
\hline
\end{tabular}
\end{table}
```

## Pendências

- Conferir no PDF compilado que a tabela cabe na largura do modelo SBC.
