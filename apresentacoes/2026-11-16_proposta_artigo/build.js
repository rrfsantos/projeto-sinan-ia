const pptxgen = require('pptxgenjs');
const { applyTheme } = require(process.env.APPLY_THEME || './apply_theme.js');

const THEME = { name: 'SINAN Proposta', headFontFace: 'Cambria', bodyFontFace: 'Calibri',
  colors: { dk1: '16232B', lt1: 'FFFFFF', dk2: '3E4A51', lt2: 'EEF2F4',
    accent1: 'B5471B', accent2: '2B5D8C', accent3: '6B7F8A', accent4: 'D9A441', accent5: '8FB3D1', accent6: 'E8C9BB',
    hlink: '2B5D8C', folHlink: '6B7F8A' } };

(async () => {
const pres = new pptxgen();
pres.layout = 'LAYOUT_WIDE';
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = 'Proposta de artigo: óbito por dengue no SINAN';
pres.author = '[Nome] e [Nome da dupla]';
const C = pres.SchemeColor;
const W = 13.333, M = 0.6, CW = W - 2 * M;

pres.defineSlideMaster({ title: 'CAPA', background: { color: C.text1 }, objects: [
  { placeholder: { options: { name: 'eyebrow', type: 'body', x: M, y: 1.2, w: CW, h: 0.4, fontSize: 14, bold: true, color: C.accent6, charSpacing: 2, margin: 0 }, text: '' } },
  { placeholder: { options: { name: 'title', type: 'title', x: M, y: 1.7, w: 12.1, h: 2.1, fontSize: 40, bold: true, color: C.background1, valign: 'top', align: 'left', margin: 0 }, text: '' } },
  { placeholder: { options: { name: 'body', type: 'body', x: M, y: 4.0, w: 11, h: 0.9, fontSize: 20, color: C.background2, valign: 'top', margin: 0 }, text: '' } },
  { placeholder: { options: { name: 'autores', type: 'body', x: M, y: 5.9, w: 11, h: 0.8, fontSize: 16, color: C.background2, valign: 'top', margin: 0 }, text: '' } },
]});
pres.defineSlideMaster({ title: 'CONTEUDO', background: { color: C.background1 }, margin: [0.6, 0.6, 0.7, 0.6],
  slideNumber: { x: W - M - 0.6, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: C.accent3, align: 'right' },
  objects: [
  { text: { text: 'Proposta de artigo · Óbito por dengue no SINAN, 2023–2025', options: { x: M, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 } } },
  { placeholder: { options: { name: 'eyebrow', type: 'body', x: M, y: 0.35, w: CW, h: 0.35, fontSize: 12, bold: true, color: C.accent1, charSpacing: 2, margin: 0 }, text: '' } },
  { placeholder: { options: { name: 'title', type: 'title', x: M, y: 0.7, w: CW, h: 0.85, fontSize: 32, bold: true, color: C.text1, valign: 'top', align: 'left', margin: 0 }, text: '' } },
]});
pres.defineSlideMaster({ title: 'FECHO', background: { color: C.text1 }, objects: [
  { placeholder: { options: { name: 'eyebrow', type: 'body', x: M, y: 0.35, w: CW, h: 0.35, fontSize: 12, bold: true, color: C.accent6, charSpacing: 2, margin: 0 }, text: '' } },
  { placeholder: { options: { name: 'title', type: 'title', x: M, y: 0.7, w: CW, h: 0.85, fontSize: 32, bold: true, color: C.background1, valign: 'top', align: 'left', margin: 0 }, text: '' } },
]});

const Y0 = 1.75; // topo do conteúdo
function slide(sec, eyebrow, title, notes) {
  const s = pres.addSlide({ masterName: 'CONTEUDO', sectionTitle: sec });
  s.addText(eyebrow.toUpperCase(), { placeholder: 'eyebrow' });
  s.addText(title, { placeholder: 'title' });
  if (notes) s.addNotes(notes);
  return s;
}
function card(s, x, y, w, h, head, body, opt = {}) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: opt.fill || C.background2 }, line: { color: opt.fill || C.background2 }, objectName: 'card ' + head });
  const runs = [];
  if (opt.num) runs.push({ text: opt.num, options: { fontSize: 28, bold: true, color: opt.numColor || C.accent1, fontFace: 'Cambria', breakLine: true } });
  runs.push({ text: head, options: { fontSize: 16, bold: true, color: C.text1, breakLine: true } });
  if (body) runs.push({ text: body, options: { fontSize: 15, color: C.text2 } });
  s.addText(runs, { x: x + 0.2, y: y + 0.15, w: w - 0.4, h: h - 0.3, valign: 'top', isTextBox: true, margin: 0, paraSpaceAfter: 4 });
}
function circleNum(s, x, y, n, color) {
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.5, h: 0.5, fill: { color: color || C.accent1 }, line: { color: color || C.accent1 }, objectName: 'marcador ' + n });
  s.addText(String(n), { x, y, w: 0.5, h: 0.5, align: 'center', valign: 'middle', fontSize: 16, bold: true, color: C.background1, isTextBox: true, margin: 0 });
}
function table(s, rows, colW, y, opt = {}) {
  const body = rows.map((r, i) => r.map(c => ({ text: c, options: i === 0
    ? { bold: true, color: C.background1, fill: { color: C.text1 }, fontSize: opt.fs || 14 }
    : { color: C.text2, fill: { color: i % 2 ? C.background1 : C.background2 }, fontSize: opt.fs || 14 } })));
  s.addTable(body, { x: M, y, w: colW.reduce((a, b) => a + b), colW, border: { type: 'solid', pt: 0.5, color: 'D5DCE0' }, valign: 'middle', margin: [4, 6, 4, 6], objectName: opt.name || 'tabela' });
}
function bullets(s, items, x, y, w, h, fs = 16) {
  s.addText(items.map((t, i) => {
    const parts = Array.isArray(t) ? t : [t];
    return { text: parts.length === 2 ? parts[1] : parts[0], options: { bullet: true, breakLine: i < items.length - 1 } };
  }).flatMap((it, i) => {
    const t = items[i];
    if (Array.isArray(t)) return [{ text: t[0] + ' ', options: { bold: true, color: C.text1, bullet: true } }, { text: t[1], options: { breakLine: i < items.length - 1 } }];
    return [it];
  }), { x, y, w, h, fontSize: fs, color: C.text2, valign: 'top', paraSpaceAfter: 8, isTextBox: true, margin: 0 });
}

// 1 Capa
pres.addSection({ title: 'Abertura' });
let s = pres.addSlide({ masterName: 'CAPA', sectionTitle: 'Abertura' });
s.addText('PROPOSTA DE ARTIGO · PROJETO FINAL DE IA', { placeholder: 'eyebrow' });
s.addText('Discriminação retrospectiva de óbito por dengue em notificações do SINAN, 2023–2025', { placeholder: 'title' });
s.addText('Metodologia detalhada: protocolo pré-especificado, desenho temporal e plano de análise', { placeholder: 'body' });
s.addText('[Nome] e [Nome da dupla] · 16 de novembro de 2026', { placeholder: 'autores' });
s.addNotes('Proposta escrita como seção de métodos do artigo. Os números de coorte descrevem os dados; os resultados ficam para o artigo.');

// 2 Estrutura
s = slide('Abertura', 'Roteiro', 'O que a proposta cobre', 'Ordem segue a estrutura de métodos do TRIPOD+AI.');
const roteiro = [['Contexto e objetivo', 'Lacuna, pergunta e o que o estudo não promete'], ['Dados e população', 'SINAN aberto, elegibilidade, desfecho e variáveis'], ['Desenho', 'Partição temporal, amostragem e pesos'], ['Modelagem', 'Pré-processamento, quatro modelos, busca e seleção'], ['Avaliação', 'Hipóteses, métricas, inferência, controles e sensibilidade'], ['Rigor e relato', 'Reprodutibilidade, limitações, TRIPOD+AI e cronograma']];
roteiro.forEach((r, i) => { const col = i % 2, row = Math.floor(i / 2); const x = M + col * 6.15, y = Y0 + row * 1.6;
  circleNum(s, x, y + 0.15, i + 1, i < 2 ? C.accent1 : C.accent2);
  s.addText([{ text: r[0], options: { bold: true, fontSize: 18, color: C.text1, breakLine: true } }, { text: r[1], options: { fontSize: 14, color: C.text2 } }], { x: x + 0.7, y, w: 5.2, h: 1.2, valign: 'top', isTextBox: true, margin: 0 }); });

// 3 Contexto
pres.addSection({ title: 'Contexto e objetivo' });
s = slide('Contexto e objetivo', 'Contexto', 'Muitos casos, poucos óbitos e uma ficha padronizada',
  'Inserir referências: epidemia de 2024, modelos prognósticos em dengue (em geral com dados hospitalares), e TRIPOD+AI. Não citar números externos sem fonte.');
card(s, M, Y0, 3.9, 2.25, 'Volume', 'Em 2024, o arquivo do SINAN tem 5,3 milhões de notificações confirmadas com evolução conhecida: 66% da coorte de três anos.', { num: '5,3 mi' });
card(s, M + 4.12, Y0, 3.9, 2.25, 'Raridade', '9.380 óbitos pelo agravo em 8,0 milhões de casos elegíveis. Avaliar com acurácia ou sem corrigir a prevalência engana.', { num: '0,12%' });
card(s, M + 8.24, Y0, 3.89, 2.25, 'Dado rotineiro', 'A ficha de notificação registra sintomas, comorbidades e sinais de alarme de forma padronizada em todo o país.', { num: '1 ficha', numColor: C.accent2 });
s.addText([{ text: 'Lacuna: ', options: { bold: true, color: C.text1 } }, { text: 'modelos prognósticos para dengue costumam usar dados clínicos e laboratoriais hospitalares [referências]. Falta medir, com protocolo rigoroso, quanto a própria ficha de notificação separa óbito de cura, e quanto disso é só idade.' }],
  { x: M, y: Y0 + 2.55, w: CW, h: 1.1, fontSize: 18, color: C.text2, valign: 'top', isTextBox: true, margin: 0 });
s.addText('Números da coorte: notebook 01 (experimento 8d1f02f96585).', { x: M, y: 6.45, w: CW, h: 0.3, fontSize: 11, color: C.accent3, isTextBox: true, margin: 0 });

// 4 Objetivo
s = slide('Contexto e objetivo', 'Objetivo e pergunta', 'Discriminação retrospectiva, não predição no atendimento',
  'Reforçar: a coorte é definida pelo encerramento (CLASSI_FIN e EVOLUCAO), então não é a população que chega com suspeita de dengue.');
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M, y: Y0, w: CW, h: 1.25, rectRadius: 0.08, fill: { color: C.text1 }, line: { color: C.text1 }, objectName: 'pergunta' });
s.addText([{ text: 'Pergunta. ', options: { bold: true, color: C.accent6 } }, { text: 'Qual a capacidade de modelos de aprendizado de máquina de discriminar óbito pelo agravo de cura entre notificações de dengue confirmadas e com evolução conhecida (SINAN 2023–2025)?', options: { color: C.background1 } }],
  { x: M + 0.3, y: Y0 + 0.1, w: CW - 0.6, h: 1.05, fontSize: 18, valign: 'middle', isTextBox: true, margin: 0 });
card(s, M, Y0 + 1.5, 6.0, 2.95, 'Objetivos específicos', '1. Medir o ganho do registro do atendimento sobre a demografia (H1).\n2. Testar se a ausência de preenchimento informa o desfecho (H2).\n3. Avaliar calibração e utilidade sob amostragem enriquecida (H3a, H3b).\n4. Comparar quatro famílias de modelos com orçamento igual (H4).');
card(s, M + 6.23, Y0 + 1.5, 5.9, 2.95, 'O que o estudo não é', 'Não é predição precoce: a ficha não registra quando cada campo foi preenchido.\nNão é ferramenta clínica: a coorte é definida por informações do encerramento.\nNão é inferência causal: atributos associados não são causas.', { fill: 'F7E9E2' });

// 5 Fonte de dados
pres.addSection({ title: 'Dados e população' });
s = slide('Dados e população', 'Fonte de dados', 'Microdados abertos do SINAN, baixados pelo próprio código',
  'Download reprodutível: o código só baixa o que falta e gera novo identificador de experimento se o arquivo for atualizado.');
table(s, [['Item', 'Descrição'],
  ['Sistema', 'SINAN, agravo dengue; portal de dados abertos do Ministério da Saúde'],
  ['Arquivos', 'DENGBR23, DENGBR24 e DENGBR25 (.csv.zip), lidos sem descompactar e concatenados'],
  ['Cobertura', 'Ano epidemiológico (domingo a sábado): DENGBR25 vai de 29/12/2024 a 03/01/2026'],
  ['Registros', '9.854.095 notificações nos três arquivos'],
  ['Dicionário', 'Dicionário de dados de 2015; códigos não documentados (EVOLUCAO = 0, CLASSI_FIN = 8) são excluídos'],
  ['Atualização', 'Arquivo de 2025 ainda recebe encerramentos; nova versão gera novo experimento']], [2.4, CW - 2.4], Y0, { fs: 14 });
s.addText('URL: s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINAN/Dengue/csv/DENGBR{aa}.csv.zip', { x: M, y: 6.45, w: CW, h: 0.3, fontSize: 11, color: C.accent3, isTextBox: true, margin: 0 });

// 6 Elegibilidade
s = slide('Dados e população', 'População e elegibilidade', 'Dengue confirmada, desfecho conhecido',
  'Excluídos por evolução ignorada ou ausente serão comparados aos incluídos (idade, sexo, comorbidades, ano) no material suplementar.');
const fx = [[M, 'Notificações 2023–2025', '9.854.095', C.accent3], [M + 4.2, 'Dengue confirmada\n(CLASSI_FIN 10, 11 ou 12)', '8.923.405', C.accent2], [M + 8.4, 'Coorte: EVOLUCAO 1 ou 2', '8.024.883', C.accent1]];
fx.forEach(([x, t, n, c], i) => {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: Y0, w: 3.73, h: 1.5, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: c, width: 2 }, objectName: 'fluxo ' + (i + 1) });
  s.addText([{ text: n, options: { fontSize: 28, bold: true, color: c, fontFace: 'Cambria', breakLine: true } }, { text: t, options: { fontSize: 14, color: C.text2 } }], { x: x + 0.2, y: Y0 + 0.12, w: 3.33, h: 1.26, valign: 'top', isTextBox: true, margin: 0 });
  if (i < 2) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 3.8, y: Y0 + 0.55, w: 0.33, h: 0.4, fill: { color: C.accent3 }, line: { color: C.accent3 }, objectName: 'seta ' + (i + 1) });
});
card(s, M, Y0 + 1.85, 4.0, 1.9, 'Exclusão 1: classificação', '930.690 notificações descartadas, inconclusivas, chikungunya ou com código fora do dicionário.', { fill: 'F7E9E2' });
card(s, M + 4.2, Y0 + 1.85, 4.0, 1.9, 'Exclusão 2: evolução', '898.522 com evolução ignorada (348.570), ausente ou 0 (547.511), óbito por outras causas (2.109) ou em investigação (332).', { fill: 'F7E9E2' });
card(s, M + 8.4, Y0 + 1.85, 3.73, 1.9, 'Desfecho', 'Óbito pelo agravo (EVOLUCAO = 2) contra cura (EVOLUCAO = 1): 9.380 óbitos e 8.015.503 curas.', { num: '0,12%' });
s.addText('Sem identificador de paciente, não é possível checar duplicidades; registros sem data são verificados (0 na base atual).', { x: M, y: 5.95, w: CW, h: 0.45, fontSize: 14, color: C.text2, isTextBox: true, margin: 0 });

// 7 Variáveis
s = slide('Dados e população', 'Atributos', 'Quatro conjuntos, com uma lista fechada de atributos',
  'B2 é treinado e reportado à parte, como demonstração de vazamento. A codificação 1 = sim, 2 = não; qualquer outro valor vira ausente.');
table(s, [['Conjunto', 'Atributos', 'Uso'],
  ['B0 · demografia', 'Idade em anos e sexo masculino', 'Linha de base da H1'],
  ['B1 · atendimento', 'B0 + gestante + 14 sintomas (febre, mialgia, cefaleia, exantema, vômito, náusea, dor nas costas, conjuntivite, artrite, artralgia, petéquias, leucopenia, prova do laço, dor retro-orbital) + 7 comorbidades (diabetes, hematológica, hepatopatia, renal, hipertensão, ácido-péptica, autoimune)', 'Conjunto principal'],
  ['B2 · retrospectivo', 'B1 + 9 sinais de alarme (ALRM_*)', 'Só demonstração: contaminado'],
  ['C · só idade', 'Idade em anos', 'Controle mínimo']], [2.3, 7.3, 2.53], Y0, { fs: 14 });
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M, y: 4.55, w: CW, h: 1.1, rectRadius: 0.08, fill: { color: 'F7E9E2' }, line: { color: 'F7E9E2' }, objectName: 'proibidas' });
s.addText([{ text: 'Nunca entram como atributo (testado no código): ', options: { bold: true, color: C.text1 } }, { text: 'sinais de gravidade (GRAV_*), CLASSI_FIN, EVOLUCAO, critério, datas de óbito, encerramento, internação, alarme e gravidade, hospitalização e exames.' }],
  { x: M + 0.25, y: 4.65, w: CW - 0.5, h: 0.9, fontSize: 14, color: C.text2, valign: 'middle', isTextBox: true, margin: 0 });

// 8 Desenho temporal
pres.addSection({ title: 'Desenho' });
s = slide('Desenho', 'Partição temporal', 'Treinar no passado, avaliar numa temporada não vista',
  'Corte por data de calendário dos primeiros sintomas. Datas de fronteira do ano epidemiológico seguem o calendário, não o arquivo.');
const parts = [[M, 5.0, 'Treino', '1os sintomas de 01/01/2023 a 31/12/2024', '7.544 óbitos · 6.636.443 curas', C.accent2],
  [M + 5.25, 3.3, 'Validação', '2025: sorteio de 50%, estratificado por óbito', '918 óbitos · 689.530 curas', C.accent1],
  [M + 8.8, 3.33, 'Teste', '2025: os outros 50%; trancado até congelar a seleção', '918 óbitos · 689.530 curas', C.text1]];
parts.forEach(([x, w, t, d, n, c]) => {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: Y0, w, h: 0.7, rectRadius: 0.08, fill: { color: c }, line: { color: c }, objectName: 'faixa ' + t });
  s.addText(t, { x: x + 0.2, y: Y0, w: w - 0.4, h: 0.7, fontSize: 18, bold: true, color: C.background1, valign: 'middle', isTextBox: true, margin: 0 });
  s.addText([{ text: d, options: { breakLine: true } }, { text: n, options: { bold: true, color: C.text1 } }], { x, y: Y0 + 0.85, w, h: 1.0, fontSize: 14, color: C.text2, valign: 'top', isTextBox: true, margin: 0 });
});
s.addText('corte: 01/01/2025', { x: M + 4.6, y: Y0 + 1.95, w: 2.4, h: 0.35, fontSize: 12, bold: true, color: C.accent1, isTextBox: true, margin: 0 });
bullets(s, [['Por quê:', 'validação e teste ficam numa temporada que o modelo nunca viu; misturar anos superestima o desempenho futuro.'],
  ['Sorteio reprodutível:', 'semente de amostragem (2026) separada das sementes dos modelos (0 a 4).'],
  ['Teste trancado:', 'a função que carrega o teste só funciona depois que a seleção é gravada em selecao_congelada.json; cada acesso vai para um log com data, hora e assinatura do código.']], M, Y0 + 2.5, CW, 2.3);

// 9 Amostragem e pesos
s = slide('Desenho', 'Desbalanceamento', 'Amostrar curas e devolver a prevalência real com pesos',
  'Correção de prevalência: logit(p) = logit(p_amostra) + log(π/(1−π)) − log(π_s/(1−π_s)), com π a prevalência real e π_s a da amostra de treino.');
card(s, M, Y0, 3.9, 2.0, 'Treino', 'Todos os óbitos e 10 curas sorteadas por óbito (1:10). A H3b compara 1:1, 1:10 e 1:50 em amostras aninhadas.', { num: '1:10', numColor: C.accent2 });
card(s, M + 4.12, Y0, 3.9, 2.0, 'Validação e teste', 'Todos os óbitos e até 200 mil curas, com peso igual ao inverso da fração sorteada de curas.', { num: '200 mil' });
card(s, M + 8.24, Y0, 3.89, 2.0, 'Correção', 'Probabilidade ajustada pela razão de chances entre a prevalência real e a do treino (correção exata, sem recalibrar).', { num: 'logit', numColor: C.text1 });
bullets(s, [['Sem SMOTE nem pesos de classe:', 'pioram a calibração sem ganho de AUC (van den Goorbergh et al., JAMIA 2022) e impedem a correção exata.'],
  ['Métricas ponderadas:', 'toda métrica de avaliação usa os pesos, de modo que reflete a prevalência de 2025 (0,13%).'],
  ['Acurácia não é reportada;', 'a PR-AUC é sempre comparada com a prevalência, o valor do acaso.']], M, Y0 + 2.35, CW, 2.4);

// 10 Pré-processamento
pres.addSection({ title: 'Modelagem' });
s = slide('Modelagem', 'Pré-processamento', 'Três formas de tratar o que não foi preenchido',
  'Pré-processamento ajustado só no treino, dentro do pipeline de cada modelo.');
[['Moda', 'Ausente vira o valor mais frequente (binários) ou a mediana (idade). Sem marca de ausência.', C.accent3],
 ['Indicadores', 'Mesma imputação, mais um indicador 0/1 de ausência por atributo. Representação principal.', C.accent1],
 ['Só ausência', 'Apenas os indicadores de ausência, sem os valores. Mede o viés de registro.', C.accent2]].forEach(([t, d, c], i) => {
  const x = M + i * 4.12; circleNum(s, x, Y0, i + 1, c);
  s.addText([{ text: t, options: { bold: true, fontSize: 18, color: C.text1, breakLine: true } }, { text: d, options: { fontSize: 14, color: C.text2 } }], { x: x + 0.65, y: Y0 - 0.05, w: 3.3, h: 1.6, valign: 'top', isTextBox: true, margin: 0 }); });
bullets(s, [['Codificação:', '1 = sim, 2 = não; branco, 9 e códigos fora do dicionário viram ausente.'],
  ['Escala:', 'padronização (média 0, desvio 1) para logística e MLP; árvores recebem os valores imputados.'],
  ['Comparação H2:', 'moda × indicadores no mesmo modelo e conjunto; "só ausência" é o controle de viés de registro.']], M, Y0 + 1.9, CW, 2.4);

// 11 Modelos e busca
s = slide('Modelagem', 'Modelos e busca', 'Quatro famílias, o mesmo orçamento de busca',
  'Custo efetivo (configurações, segundos, árvores ou iterações usadas) é registrado por modelo, além do orçamento máximo.');
table(s, [['Modelo', 'Implementação', 'Espaço de busca'],
  ['Regressão logística', 'scikit-learn', 'C ~ log-uniforme(10⁻³, 10)'],
  ['Random Forest', 'scikit-learn', 'árvores {200, 400}; profundidade {6, 10, livre}; folha mínima {5, 20, 50}; atributos {√p, 0,5}'],
  ['Gradient boosting', 'XGBoost 3.4.1', 'árvores {100, 300, 600}; taxa {0,03; 0,1}; profundidade {3, 4, 6}; peso mínimo {1, 5, 20}; subamostra e colunas {0,7; 1}'],
  ['MLP', 'scikit-learn', 'camadas {(32), (64), (64, 32), (128, 64)}; α ~ log-uniforme(10⁻⁵, 10⁻²); taxa inicial {10⁻³, 3·10⁻³}']], [2.5, 1.9, 7.73], Y0, { fs: 14 });
card(s, M, 4.55, 3.9, 1.3, '8 configurações', 'sorteadas por modelo e semente (ParameterSampler)', { fill: C.background2 });
card(s, M + 4.12, 4.55, 3.9, 1.3, '5 sementes', 'variam busca e inicialização; a amostra de treino é a mesma', { fill: C.background2 });
card(s, M + 8.24, 4.55, 3.89, 1.3, 'Seleção', 'pela AUC ponderada na validação; modelo principal congelado antes do teste', { fill: C.background2 });

// 12 Hipóteses
pres.addSection({ title: 'Avaliação' });
s = slide('Avaliação', 'Hipóteses', 'Cinco contrastes definidos antes de abrir o teste',
  'Todos os contrastes e a regra de limiar estão gravados em selecao_congelada.json antes do primeiro acesso ao teste.');
table(s, [['', 'Pergunta', 'Contraste no teste', 'Leitura'],
  ['H1', 'O atendimento melhora a discriminação sobre a demografia?', 'AUC B1 − B0, por modelo', 'IC 95% acima de 0 e consistente nas sementes'],
  ['H2', 'A ausência de preenchimento informa o desfecho?', 'indicadores − moda; só ausência contra 0,5', 'Diferença com IC acima de 0'],
  ['H3a', 'Amostra enriquecida descalibra o risco?', 'bruta × corrigida × isotônica, nos 4 modelos', 'ECE, CITL, inclinação; VPP real × VPP na amostra'],
  ['H3b', 'A razão curas:óbito do treino muda o resultado?', '1:1, 1:10, 1:50 com hiperparâmetros fixos', 'AUC e calibração após correção'],
  ['H4', 'Há diferença consistente entre modelos?', 'cada modelo − logística, em B1', 'IC 95% e sinal nas 5 sementes']], [0.7, 4.0, 3.9, 3.53], Y0, { fs: 14 });

// 13 Métricas e inferência
s = slide('Avaliação', 'Métricas e inferência', 'Discriminação, calibração e o custo em alertas',
  'Com 5 sementes, o menor p bilateral exato de Wilcoxon é 0,0625; por isso o relato usa tamanho de efeito, consistência e IC por bootstrap.');
const mets = [['Discriminação', 'AUC e PR-AUC (contra a prevalência)'], ['Calibração', 'Brier, ECE (10 faixas), calibração no geral e inclinação'], ['Limiar', 'Fixado na validação para sensibilidade de 80%'], ['No limiar', 'Sensibilidade, especificidade, VPP, alertas por óbito detectado e por 1.000 casos']];
mets.forEach(([t, d], i) => { const x = M + i * 3.1; s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: Y0, w: 2.9, h: 1.55, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: C.background2 }, objectName: 'métrica ' + t });
  s.addText([{ text: t, options: { bold: true, fontSize: 16, color: C.accent1, breakLine: true } }, { text: d, options: { fontSize: 14, color: C.text2 } }], { x: x + 0.2, y: Y0 + 0.15, w: 2.5, h: 1.3, valign: 'top', isTextBox: true, margin: 0 }); });
bullets(s, [['IC 95%:', 'bootstrap pareado no teste, 1.000 reamostragens, mantendo os pesos; o mesmo sorteio para os dois lados de cada contraste.'],
  ['Consistência:', 'número de sementes, entre 5, em que o contraste tem o sinal esperado.'],
  ['Subgrupos:', 'AUC e calibração por sexo, faixa etária (0–19 a 80+) e trimestre de 2025, com IC 95%.']], M, Y0 + 1.9, CW, 2.6);

// 14 Controles e sensibilidade
s = slide('Avaliação', 'Controles e sensibilidade', 'Verificações que podem derrubar o resultado principal',
  'A sensibilidade por k-fold e o SHAP são somente leitura em relação ao experimento: não abrem o teste nem alteram a pasta do experimento.');
const ctr = [['Rótulos embaralhados', 'Mesmo pipeline com desfecho permutado; espera-se AUC ≈ 0,5 (detecta vazamento).'],
  ['Só idade', 'Logística com idade; mostra quanto do sinal demográfico é idade.'],
  ['AUC dentro de faixas etárias', 'Separa o sinal do atendimento do efeito da idade.'],
  ['B2 contaminado', 'Mostra o efeito de informação posterior: ALRM_* só existem para CLASSI_FIN 11 e 12.'],
  ['Hiperparâmetros por k-fold', 'Escolha alternativa no treino (5 dobras e 2023 → 2024) para medir o otimismo da seleção.'],
  ['SHAP (TreeSHAP)', 'Importância e direção por atributo no modelo principal, na validação.']];
ctr.forEach(([t, d], i) => { const col = i % 2, row = Math.floor(i / 2); const x = M + col * 6.15, y = Y0 + row * 1.5;
  circleNum(s, x, y + 0.05, i + 1, col ? C.accent2 : C.accent1);
  s.addText([{ text: t, options: { bold: true, fontSize: 16, color: C.text1, breakLine: true } }, { text: d, options: { fontSize: 14, color: C.text2 } }], { x: x + 0.7, y, w: 5.2, h: 1.3, valign: 'top', isTextBox: true, margin: 0 }); });

// 15 Rigor
pres.addSection({ title: 'Rigor e relato' });
s = slide('Rigor e relato', 'Reprodutibilidade', 'Tudo rastreável do download ao número no texto',
  'Mesmo protocolo de rigor do projeto da Lottery Ticket: configuração única, sementes, orçamento igual, seleção só na validação, teste reservado.');
const rig = [['Identificador do experimento', 'Derivado da configuração: mudar qualquer parâmetro cria uma pasta nova.'], ['Código verificado', 'SHA-256 do código e assinaturas do núcleo e das métricas; núcleo diferente = erro.'], ['Artefatos verificados', 'SHA-256 de cada Parquet e modelo no manifesto, conferido na leitura.'], ['Auditoria independente', 'Notebook 06 confere código, artefatos, horários e acessos ao teste sem escrever nada.'], ['Testes automatizados', 'pytest com base sintética; lista de atributos proibidos testada.'], ['Ambiente', 'Versões registradas no config.json; reexecução em ambiente limpo antes da entrega.']];
rig.forEach(([t, d], i) => { const col = i % 3, row = Math.floor(i / 3); card(s, M + col * 4.12, Y0 + row * 1.9, col === 2 ? 3.89 : 3.9, 1.7, t, d, { fill: row ? C.background2 : 'F7E9E2' }); });

// 16 Limitações
s = slide('Rigor e relato', 'Limitações previstas', 'O que o desenho não resolve',
  'Cada limitação vira um parágrafo da discussão, com a análise que a mede quando houver.');
table(s, [['Limitação', 'Consequência', 'Como tratamos'],
  ['Momento do preenchimento desconhecido', 'B1 pode conter informação posterior ao atendimento', 'Pergunta retrospectiva; B2 como demonstração'],
  ['Sintomas e comorbidades sem branco', '"Não" pode ser padrão do sistema; H2 fica limitada', 'Relatar ausência por campo e por classificação'],
  ['Exclusão por evolução desconhecida', 'Possível viés de seleção (898 mil casos)', 'Comparar incluídos × excluídos'],
  ['Prevalência muito baixa', 'VPP baixo mesmo com boa AUC', 'Reportar alertas por óbito detectado'],
  ['Uma amostra de treino', 'Sementes não captam a variação do sorteio de curas', 'Declarar; IC por bootstrap no teste'],
  ['Sem validação externa', 'Só 2025, mesmo sistema e regras', 'Desenho temporal; sugerir validação futura']], [3.3, 4.6, 4.23], Y0, { fs: 14 });

// 17 Relato e cronograma
s = slide('Rigor e relato', 'Relato e cronograma', 'Artigo no formato TRIPOD+AI, entrega em 08/12',
  'Datas internas da dupla; a única avaliação é a entrega completa em 08/12.');
card(s, M, Y0, 5.6, 4.1, 'Estrutura do artigo', 'Introdução e trabalhos relacionados\nMétodos: fonte, população, desfecho, atributos, desenho, modelos, avaliação (checklist TRIPOD+AI)\nResultados: fluxograma, H1 a H4, controles, subgrupos\nDiscussão: limitações, utilidade, próximos passos\nSuplemento: incluídos × excluídos, SHAP e análise de sensibilidade', { fill: C.background2 });
const crono = [['21/11', 'Resultados por hipótese consolidados'], ['28/11', 'Rascunho completo do artigo'], ['04/12', 'Reexecução limpa e congelamento (tag)'], ['07/12', 'Conferência de todos os números'], ['08/12', 'Entrega final']];
crono.forEach(([d, t], i) => { const y = Y0 + i * 0.88;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M + 6.0, y, w: 1.3, h: 0.6, rectRadius: 0.08, fill: { color: i === 4 ? C.accent1 : C.text1 }, line: { color: i === 4 ? C.accent1 : C.text1 }, objectName: 'data ' + d });
  s.addText(d, { x: M + 6.0, y, w: 1.3, h: 0.6, align: 'center', valign: 'middle', fontSize: 16, bold: true, color: C.background1, isTextBox: true, margin: 0 });
  s.addText(t, { x: M + 7.5, y, w: 4.6, h: 0.6, valign: 'middle', fontSize: 15, color: C.text2, isTextBox: true, margin: 0 }); });

// 18 Fecho
pres.addSection({ title: 'Fechamento' });
s = pres.addSlide({ masterName: 'FECHO', sectionTitle: 'Fechamento' });
s.addText('PARA DISCUTIR', { placeholder: 'eyebrow' });
s.addText('Pontos em que a orientação muda o artigo', { placeholder: 'title' });
const qs = ['A formulação retrospectiva está clara o bastante para evitar leitura como predição precoce?', 'Reportar a MLP junto do gradient boosting, ou só o modelo principal e a logística?', 'Como apresentar o VPP baixo sem esvaziar o resultado de discriminação?', 'Vale incluir a sensibilidade com óbito em investigação contado como óbito?'];
qs.forEach((q, i) => { const y = Y0 + i * 1.15; circleNum(s, M, y + 0.1, i + 1, C.accent1);
  s.addText(q, { x: M + 0.75, y, w: 11.3, h: 0.75, fontSize: 18, color: C.background2, valign: 'middle', isTextBox: true, margin: 0 }); });
s.addNotes('A última pergunta usa a opção evolucao4_como_obito do código, que ainda não foi executada.');

await pres.writeFile({ fileName: 'Proposta_artigo_SINAN_metodologia.pptx' });
await applyTheme('Proposta_artigo_SINAN_metodologia.pptx', THEME);
console.log('ok');
})();
