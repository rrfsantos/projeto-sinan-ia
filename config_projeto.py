"""Configuração ÚNICA do projeto. Todos os notebooks importam CFG daqui.

Edite só este arquivo. Qualquer mudança gera um novo identificador de experimento
(pasta nova em resultados/), então resultados de configurações diferentes nunca se misturam.
"""
from sinan_ia import Config, baixar_sinan_dengue, gerar_bases_sinteticas_por_ano

# True: gera e usa bases sintéticas (sem dados reais), uma por ano, para testar o pipeline.
USAR_BASE_SINTETICA = False

ANOS = (2023, 2024, 2025)

# Download automático do portal de dados abertos do Ministério da Saúde:
#   https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINAN/Dengue/csv/DENGBRaa.csv.zip
# Só baixa o que ainda não existe em PASTA_DADOS (o .zip é lido direto, sem descompactar).
# ATUALIZAR_DOWNLOAD = True baixa de novo (ex.: 2025 atualizado) -> novo experimento.
PASTA_DADOS = "dados_brutos"
ATUALIZAR_DOWNLOAD = False

if USAR_BASE_SINTETICA:
    CAMINHOS_ARQUIVOS = gerar_bases_sinteticas_por_ano("dados_sinteticos", anos=ANOS)
else:
    CAMINHOS_ARQUIVOS = baixar_sinan_dengue(ANOS, pasta=PASTA_DADOS, forcar=ATUALIZAR_DOWNLOAD)

CFG = Config(
    caminho_arquivo=CAMINHOS_ARQUIVOS,
    agravo="dengue",                  # CLASSI_FIN 10–12; "chikungunya" (13) seria outro experimento
    evolucao4_como_obito=False,       # True = análise de sensibilidade (EVOLUCAO=4 vira óbito)
    # Partição: treino = 2023 + 2024 (1os sintomas antes de 2025-01-01);
    # 2025 sorteado 50/50, estratificado por óbito, em validação e teste.
    cortes_temporais=("2025-01-01",),
    frac_validacao_pos_corte=0.5,
    razao_curas_por_obito_treino=10,
    max_curas_avaliacao=200_000,
    semente_amostragem=2026,
    sementes_modelo=(0, 1, 2, 3, 4),
    orcamento_busca=8,
    n_bootstrap=1000,
)
