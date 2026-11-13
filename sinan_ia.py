"""sinan_ia — código compartilhado do projeto final de IA.

Predição de óbito pelo agravo em casos de dengue notificados no SINAN, com o mesmo
protocolo de rigor do projeto da Lottery Ticket (DP): notebooks modulares, testes
automatizados, 5 sementes, controles, baselines com orçamento igual, seleção só na
validação, teste reservado e registro rastreável de cada resultado.

Todos os notebooks importam este módulo e a configuração única de `config_projeto.py`.
Nada de configuração é redefinido dentro dos notebooks.
"""
from __future__ import annotations

import codecs
import csv
import gzip
import hashlib
import io
import json
import time
import unicodedata
import warnings
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

VERSAO_CODIGO = "1.4.0"  # mude ao alterar a lógica: gera novo identificador de experimento

# ---------------------------------------------------------------------------
# 1. Esquema (nomes canônicos: maiúsculos e SEM acento)
# ---------------------------------------------------------------------------
SINTOMAS = ["FEBRE", "MIALGIA", "CEFALEIA", "EXANTEMA", "VOMITO", "NAUSEA",
            "DOR_COSTAS", "CONJUNTVIT", "ARTRITE", "ARTRALGIA", "PETEQUIA_N",
            "LEUCOPENIA", "LACO", "DOR_RETRO"]
COMORBIDADES = ["DIABETES", "HEMATOLOG", "HEPATOPAT", "RENAL", "HIPERTENSA",
                "ACIDO_PEPT", "AUTO_IMUNE"]
ALARME = ["ALRM_HIPOT", "ALRM_PLAQ", "ALRM_VOM", "ALRM_SANG", "ALRM_HEMAT",
          "ALRM_ABDOM", "ALRM_LETAR", "ALRM_HEPAT", "ALRM_LIQ"]
GRAVIDADE = ["GRAV_PULSO", "GRAV_CONV", "GRAV_ENCH", "GRAV_INSUF", "GRAV_TAQUI",
             "GRAV_EXTRE", "GRAV_HIPOT", "GRAV_HEMAT", "GRAV_MELEN", "GRAV_METRO",
             "GRAV_SANG", "GRAV_AST", "GRAV_MIOC", "GRAV_CONSC", "GRAV_ORGAO"]
DEMOGRAFIA_BRUTA = ["NU_IDADE_N", "CS_SEXO", "CS_GESTANT"]  # seção de notificação (fora do PDF)
DATAS = ["DT_SIN_PRI", "DT_NOTIFIC"]
ALVO_E_COORTE = ["EVOLUCAO", "CLASSI_FIN", "ID_AGRAVO"]

COLUNAS_LIDAS = ALVO_E_COORTE + DEMOGRAFIA_BRUTA + DATAS + SINTOMAS + COMORBIDADES + ALARME

# Nada disto pode virar atributo: desfecho, classificação final, gravidade, datas
# posteriores, hospitalização e exames. Testado em tests/test_sinan_ia.py.
PROIBIDAS = set(GRAVIDADE) | {
    "EVOLUCAO", "CLASSI_FIN", "CRITERIO", "CLINIC_CHIK", "DT_OBITO", "DT_ENCERRA",
    "HOSPITALIZ", "DT_INTERNA", "DT_ALRM", "DT_GRAV", "ID_AGRAVO",
    "obito", "classi_fin", "peso", "particao", "data_ref", "id_linha"}

# Atributos já codificados (nomes usados pelos modelos)
DEMOGRAFIA = ["idade_anos", "sexo_masc"]
CONJUNTOS = {
    # H1: demografia × dados potencialmente disponíveis no atendimento
    "B0_demografia": DEMOGRAFIA,
    "B1_atendimento": DEMOGRAFIA + ["gestante"] + SINTOMAS + COMORBIDADES,
    # B2 é RETROSPECTIVO e CONTAMINADO: pelo dicionário (campo 68), os ALRM_* só são habilitados se
    # CLASSI_FIN = 11 ou 12, então sua presença/ausência revela a classificação final. Não entra em
    # contrastes preditivos; é reportado à parte, como demonstração do vazamento.
    "B2_retrospectivo": DEMOGRAFIA + ["gestante"] + SINTOMAS + COMORBIDADES + ALARME,
    # Controle: idade sozinha
    "C_so_idade": ["idade_anos"],
}

CLASSES_COORTE = {"dengue": (10, 11, 12), "chikungunya": (13,)}
CLASSIFICACAO_ANTIGA = (1, 2, 3, 4)  # SINAN anterior a 2014


# ---------------------------------------------------------------------------
# 2. Configuração única e registro rastreável
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Config:
    caminho_arquivo: object                 # um caminho (str) ou vários (tupla), ex.: um por ano
    agravo: str = "dengue"
    evolucao4_como_obito: bool = False      # análise de sensibilidade
    # Partição TEMPORAL por data de 1os sintomas:
    #  - 1 data  ("2025-01-01",): treino antes do corte; o período posterior é sorteado
    #    (estratificado por óbito) em validação e teste, com `frac_validacao_pos_corte`;
    #  - 2 datas: treino | validação | teste em blocos de tempo;
    #  - None: quantis de casos com `frac_treino` e `frac_validacao`.
    cortes_temporais: tuple = None
    frac_validacao_pos_corte: float = 0.5
    frac_treino: float = 0.6
    frac_validacao: float = 0.2
    razao_curas_por_obito_treino: int = 10  # amostra enriquecida só no treino
    razoes_sensibilidade: tuple = (1, 10, 50)  # H3b: curas por óbito no treino (amostras aninhadas)
    max_curas_avaliacao: int = 200_000      # validação/teste: subamostra de curas com pesos
    semente_amostragem: int = 2026          # separada das sementes de modelo
    sementes_modelo: tuple = (0, 1, 2, 3, 4)
    orcamento_busca: int = 8                # nº de configurações por modelo e semente (igual para todos)
    n_bootstrap: int = 1000
    tamanho_lote: int = 200_000
    pasta_resultados: str = "resultados"

    def __post_init__(self):
        if self.agravo not in CLASSES_COORTE:
            raise ValueError(f"agravo deve ser um de {list(CLASSES_COORTE)}")
        if not 0 < self.frac_treino < 1 or not 0 < self.frac_validacao < 1 \
                or self.frac_treino + self.frac_validacao >= 1:
            raise ValueError("frações de partição inválidas")
        if len(set(self.sementes_modelo)) != len(self.sementes_modelo):
            raise ValueError("sementes de modelo repetidas")
        if self.cortes_temporais is not None:
            cs = [pd.Timestamp(c) for c in self.cortes_temporais]
            if len(cs) not in (1, 2) or (len(cs) == 2 and not cs[0] < cs[1]):
                raise ValueError("cortes_temporais: 1 data, ou 2 datas crescentes")
        if not 0 < self.frac_validacao_pos_corte < 1:
            raise ValueError("frac_validacao_pos_corte deve estar entre 0 e 1")
        if not self.arquivos:
            raise ValueError("informe ao menos um arquivo")
        if self.razoes_sensibilidade and self.razao_curas_por_obito_treino not in self.razoes_sensibilidade:
            raise ValueError("razoes_sensibilidade deve incluir razao_curas_por_obito_treino")

    @property
    def arquivos(self) -> tuple:
        c = self.caminho_arquivo
        return (str(c),) if isinstance(c, (str, Path)) else tuple(str(x) for x in c)

    @property
    def classes_coorte(self):
        return CLASSES_COORTE[self.agravo]

    def como_dict(self):
        d = asdict(self)
        d["sementes_modelo"] = list(self.sementes_modelo)
        d["cortes_temporais"] = list(self.cortes_temporais) if self.cortes_temporais else None
        d["razoes_sensibilidade"] = list(self.razoes_sensibilidade or [])
        # o caminho não entra na identidade: o conteúdo do arquivo entra pela impressão digital
        d.pop("caminho_arquivo")
        d.pop("pasta_resultados")
        return d


def _sha256_arquivo(caminho, bloco=1 << 20):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for parte in iter(lambda: f.read(bloco), b""):
            h.update(parte)
    return h.hexdigest()


def impressao_arquivo(caminho, n_bytes=4 << 20):
    """Impressão digital rápida: tamanho + SHA-256 do início e do fim do arquivo."""
    p = Path(caminho)
    tamanho = p.stat().st_size
    h = hashlib.sha256(str(tamanho).encode())
    with open(p, "rb") as f:
        h.update(f.read(n_bytes))
        if tamanho > n_bytes:
            f.seek(max(tamanho - n_bytes, n_bytes))
            h.update(f.read(n_bytes))
    return {"tamanho_bytes": tamanho, "sha256_parcial": h.hexdigest()}


def impressao_dados(cfg):
    """Impressões de todos os arquivos (a ordem não importa)."""
    return sorted((impressao_arquivo(a) for a in cfg.arquivos), key=lambda d: d["sha256_parcial"])


def versoes_ambiente() -> dict:
    """Versões efetivamente usadas (registradas em config.json; não entram no identificador)."""
    import platform
    import importlib.metadata as md
    v = {"python": platform.python_version()}
    for pkg in ["numpy", "pandas", "scikit-learn", "scipy", "pyarrow", "xgboost", "joblib"]:
        try:
            v[pkg] = md.version(pkg)
        except md.PackageNotFoundError:
            v[pkg] = None
    return v


def implementacao_gb():
    try:
        import xgboost  # noqa: F401
        return "xgboost"
    except ImportError:
        return "sklearn_hist_gb"


# ---------------------------------------------------------------------------
# Assinaturas do código: provam que dados, modelos e seleção não mudaram
# ---------------------------------------------------------------------------
# NÚCLEO = tudo que determina a coorte, as amostras, os modelos e a seleção na validação.
# Se o núcleo mudar, os resultados de um experimento deixam de ser reprodutíveis com o código atual.
NUCLEO = ["Config", "normalizar_nome", "mapear_colunas", "_separador_csv", "_tipo_arquivo",
          "_ler_lotes_brutos", "_colunas_arquivo", "converter_para_parquet", "iterar_parquet",
          "codificar_inteiro", "codificar_sim_nao", "detectar_formato_idade", "decodificar_idade",
          "codificar_sexo", "codificar_gestante", "codificar_data", "construir_coorte",
          "atributos_disponiveis", "particionar_temporal", "amostrar_particoes", "selecionar_razao",
          "prevalencias_por_razao", "espacos_busca", "_indicadores_ausencia", "preprocessador",
          "construir_modelo", "custo_efetivo", "corrigir_prevalencia", "treinar_com_busca",
          "_params_json", "chave_condicao", "params_de_json", "pi_amostra_treino", "executar_condicao",
          "implementacao_gb"]
NUCLEO_CONSTANTES = ["SINTOMAS", "COMORBIDADES", "ALARME", "DEMOGRAFIA", "DATAS", "ALVO_E_COORTE",
                     "DEMOGRAFIA_BRUTA", "COLUNAS_LIDAS", "CONJUNTOS", "CLASSES_COORTE", "MODELOS"]
# MÉTRICAS = como os resultados são medidos e reportados (não muda modelos nem seleção).
METRICAS = ["ece_ponderado", "calibracao_logistica", "metricas", "limiar_para_sensibilidade",
            "metricas_limiar", "bootstrap", "resumir_sementes", "contraste_pareado", "metricas_subgrupos",
            "ausencia_por_classe", "ausencia_por_classificacao", "comparar_incluidos_excluidos"]


def assinatura_codigo(modulo=None) -> dict:
    """SHA-256 (12 caracteres) do código-fonte do núcleo e das métricas de um módulo sinan_ia."""
    import inspect
    import sys
    m = modulo or sys.modules[__name__]
    def h(nomes, constantes=()):
        partes = []
        for n in nomes:
            obj = getattr(m, n, None)
            partes.append(f"{n}=" + (inspect.getsource(obj) if obj is not None else "<ausente>"))
        for n in constantes:
            partes.append(f"{n}=" + json.dumps(getattr(m, n, None), sort_keys=True, default=str))
        return hashlib.sha256("\n".join(partes).encode()).hexdigest()[:12]
    return {"nucleo": h(NUCLEO, NUCLEO_CONSTANTES), "metricas": h(METRICAS)}


# Versões publicadas do módulo (SHA-256 do arquivo, 12 caracteres) e suas assinaturas, calculadas com
# assinatura_codigo() sobre o arquivo de cada commit do repositório. Usadas para verificar experimentos
# criados antes de as assinaturas serem gravadas em config.json.
VERSOES_CONHECIDAS = {
    "a98bd659136c": {"commit": "01cf4c5", "versao": "1.4.0", "nucleo": "2ea3a9266381", "metricas": "5a0da8d9c039",
                     "mudanca": "versão em que o experimento v1.4.0 foi criado"},
    "3a921d792c5d": {"commit": "ea8054f", "versao": "1.4.0", "nucleo": "2ea3a9266381", "metricas": "5ef9b81efdb2",
                     "mudanca": "metricas_subgrupos: idade/sexo ausentes ficam fora dos subgrupos"},
    "b37b5d058035": {"commit": "f84f8e8", "versao": "1.4.0", "nucleo": "2ea3a9266381", "metricas": "d514094ebd3b",
                     "mudanca": "calibracao_logistica: NaN sob separação perfeita; base sintética com ausentes"},
}


def comparar_definicoes(arquivo_a, arquivo_b) -> pd.DataFrame:
    """Compara, definição a definição (funções, classes e constantes de topo), dois arquivos-fonte do
    módulo. Não importa nem executa os arquivos: lê o texto com `ast`. Cada definição recebe a categoria
    núcleo / métricas / infraestrutura, conforme NUCLEO, NUCLEO_CONSTANTES e METRICAS."""
    import ast
    def defs(caminho):
        texto = Path(caminho).read_text(encoding="utf-8")
        saida = {}
        for no in ast.parse(texto).body:
            if isinstance(no, (ast.FunctionDef, ast.ClassDef)):
                saida[no.name] = ast.get_source_segment(texto, no)
            elif isinstance(no, ast.Assign):
                for alvo in no.targets:
                    if isinstance(alvo, ast.Name):
                        saida[alvo.id] = ast.get_source_segment(texto, no)
        return saida
    a, b = defs(arquivo_a), defs(arquivo_b)
    linhas = []
    for nome in sorted(set(a) | set(b)):
        categoria = ("núcleo" if nome in NUCLEO or nome in NUCLEO_CONSTANTES else
                     "métricas" if nome in METRICAS else "infraestrutura")
        estado = ("igual" if a.get(nome) == b.get(nome) else
                  "nova" if nome not in a else "removida" if nome not in b else "alterada")
        linhas.append({"definicao": nome, "categoria": categoria, "estado": estado})
    return pd.DataFrame(linhas)


def _sha_modulo():
    return _sha256_arquivo(__file__)


class Registro:
    """Identificador de experimento = hash(configuração + dados + versão do código + ambiente).

    Mudar QUALQUER parâmetro cria outra pasta; resultados antigos nunca são reaproveitados
    sob uma configuração diferente (problema apontado no parecer da LTH). Artefatos são
    gravados com SHA-256 e conferidos na leitura.
    """

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.payload = {"config": cfg.como_dict(),
                        "impressao_dados": impressao_dados(cfg),
                        "versao_codigo": VERSAO_CODIGO,
                        "implementacao_gb": implementacao_gb()}
        bruto = json.dumps(self.payload, sort_keys=True).encode()
        self.exp_id = hashlib.sha256(bruto).hexdigest()[:12]
        self.pasta = Path(cfg.pasta_resultados) / self.exp_id
        (self.pasta / "modelos").mkdir(parents=True, exist_ok=True)
        arq = self.pasta / "config.json"
        if arq.exists():
            gravado = json.loads(arq.read_text())
            if gravado.get("payload") != self.payload:
                raise RuntimeError(
                    f"config.json em {self.pasta} diverge da configuração atual. "
                    "Não reaproveite resultados: apague a pasta ou restaure a configuração.")
            self._verificar_codigo(gravado)
            atuais = versoes_ambiente()
            difs = {k: (gravado.get("ambiente", {}).get(k), v) for k, v in atuais.items()
                    if gravado.get("ambiente", {}).get(k) != v}
            if difs:
                warnings.warn(f"Versões diferentes das do início do experimento: {difs}. "
                              "Resultados podem variar levemente; registre isso no relatório.")
        else:
            arq.write_text(json.dumps({"payload": self.payload, "exp_id": self.exp_id,
                                       "sha256_modulo": _sha256_arquivo(__file__),
                                       "ambiente": versoes_ambiente(),
                                       "assinaturas": assinatura_codigo(),
                                       "criado_em": time.strftime("%Y-%m-%d %H:%M:%S")},
                                      indent=2, ensure_ascii=False))

        self._registrar_historico()

    # --- integridade do código ---------------------------------------------
    def assinaturas_registradas(self, gravado=None):
        """Assinaturas do código com que o experimento foi criado (config.json ou tabela de versões)."""
        gravado = gravado or json.loads((self.pasta / "config.json").read_text())
        if "assinaturas" in gravado:
            return gravado["assinaturas"], "config.json"
        conhecida = VERSOES_CONHECIDAS.get(gravado.get("sha256_modulo", "")[:12])
        if conhecida and conhecida["nucleo"]:
            return {"nucleo": conhecida["nucleo"], "metricas": conhecida["metricas"]}, \
                f"tabela VERSOES_CONHECIDAS (commit {conhecida['commit']})"
        return None, "desconhecida"

    def _verificar_codigo(self, gravado):
        if gravado.get("sha256_modulo") == _sha_modulo():
            return
        ref, origem = self.assinaturas_registradas(gravado)
        atual = assinatura_codigo()
        if ref is None:
            warnings.warn("Código diferente do registrado e sem assinatura conhecida: não é possível provar "
                          "que dados, modelos e seleção são os mesmos. Use o commit registrado.")
        elif ref["nucleo"] != atual["nucleo"]:
            raise RuntimeError(
                f"O NÚCLEO do código (coorte, amostras, modelos, seleção) mudou desde a criação do experimento "
                f"({ref['nucleo']} -> {atual['nucleo']}). Os resultados gravados não correspondem a este código: "
                "volte ao commit registrado ou crie um novo experimento (mude VERSAO_CODIGO).")
        elif ref["metricas"] != atual["metricas"]:
            warnings.warn("Código mudou fora do núcleo: as funções de MÉTRICAS diferem da criação do experimento "
                          f"(núcleo idêntico, {origem}). Veja o notebook 06.")

    def _registrar_historico(self):
        linha = {"quando": time.strftime("%Y-%m-%d %H:%M:%S"), "sha256_modulo": _sha_modulo(),
                 **assinatura_codigo()}
        with open(self.pasta / "historico_codigo.jsonl", "a") as f:
            f.write(json.dumps(linha) + "\n")

    # --- manifesto de artefatos -------------------------------------------
    @property
    def _arq_manifesto(self):
        return self.pasta / "manifesto.json"

    def manifesto(self):
        if self._arq_manifesto.exists():
            return json.loads(self._arq_manifesto.read_text())
        return {"artefatos": {}, "metadados": {}}

    def _gravar_manifesto(self, m):
        self._arq_manifesto.write_text(json.dumps(m, indent=2, ensure_ascii=False, default=str))

    def salvar_artefato(self, nome, df: pd.DataFrame):
        caminho = self.pasta / f"{nome}.parquet"
        df.to_parquet(caminho, index=False)
        m = self.manifesto()
        m["artefatos"][nome] = {"sha256": _sha256_arquivo(caminho), "linhas": int(len(df))}
        self._gravar_manifesto(m)
        return caminho

    def carregar_artefato(self, nome) -> pd.DataFrame:
        caminho = self.pasta / f"{nome}.parquet"
        m = self.manifesto()
        if nome not in m["artefatos"]:
            raise FileNotFoundError(f"Artefato '{nome}' não registrado. Rode o notebook 01.")
        if _sha256_arquivo(caminho) != m["artefatos"][nome]["sha256"]:
            raise RuntimeError(f"Artefato '{nome}' foi alterado fora do pipeline.")
        return pd.read_parquet(caminho)

    def salvar_metadados(self, chave, valor):
        m = self.manifesto()
        m["metadados"][chave] = valor
        self._gravar_manifesto(m)

    def metadados(self, chave):
        m = self.manifesto()["metadados"]
        if chave not in m:
            raise KeyError(f"Metadado '{chave}' ausente. Rode os notebooks anteriores.")
        return m[chave]

    def salvar_tabela(self, df: pd.DataFrame, nome):
        (self.pasta / "tabelas").mkdir(exist_ok=True)
        df.to_csv(self.pasta / "tabelas" / f"{nome}.csv", index=False)

    def salvar_figura(self, fig, nome):
        (self.pasta / "figuras").mkdir(exist_ok=True)
        fig.savefig(self.pasta / "figuras" / f"{nome}.png", dpi=200, bbox_inches="tight")

    # --- resultados de validação (cache seguro) --------------------------------
    @property
    def _arq_resultados(self):
        return self.pasta / "resultados_validacao.csv"

    def resultados(self) -> pd.DataFrame:
        if self._arq_resultados.exists():
            return pd.read_csv(self._arq_resultados)
        return pd.DataFrame()

    def registrar_resultado(self, linha: dict):
        df = pd.DataFrame([linha])
        df.to_csv(self._arq_resultados, mode="a", index=False,
                  header=not self._arq_resultados.exists())

    # --- teste reservado ---------------------------------------------------
    @property
    def arq_selecao(self):
        return self.pasta / "selecao_congelada.json"

    def congelar_selecao(self, selecao: dict):
        if self.arq_selecao.exists():
            raise RuntimeError("Seleção já congelada. Para mudar, crie novo experimento.")
        selecao = dict(selecao, congelado_em=time.strftime("%Y-%m-%d %H:%M:%S"))
        self.arq_selecao.write_text(json.dumps(selecao, indent=2, ensure_ascii=False))

    def selecao_congelada(self):
        if not self.arq_selecao.exists():
            raise RuntimeError("Seleção não congelada: rode o notebook 04 antes de abrir o teste.")
        return json.loads(self.arq_selecao.read_text())


def carregar_particao(reg: Registro, nome: str, liberar_teste: bool = False) -> pd.DataFrame:
    """Treino e validação ficam livres; o teste só abre após congelar a seleção (notebook 04)."""
    if nome not in ("treino", "validacao", "teste"):
        raise ValueError(nome)
    if nome == "teste":
        if not liberar_teste:
            raise PermissionError("O teste é reservado para o notebook 05 (liberar_teste=True).")
        reg.selecao_congelada()
        log = reg.pasta / "acessos_teste.log"
        with open(log, "a") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " " + json.dumps(
                {"sha256_modulo": _sha_modulo()[:12], **assinatura_codigo()}) + "\n")
    df = reg.carregar_artefato("amostras")
    return df[df["particao"] == nome].reset_index(drop=True)


# ---------------------------------------------------------------------------
# 3. Leitura e conversão (uma vez) para Parquet
# ---------------------------------------------------------------------------
def normalizar_nome(nome) -> str:
    """'PETÉQUIA_N' -> 'PETEQUIA_N'; ' ácido_pept' -> 'ACIDO_PEPT'."""
    s = unicodedata.normalize("NFKD", str(nome))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s.strip().upper()


def mapear_colunas(colunas) -> dict:
    """Nome canônico -> nome original. Falha se dois nomes colidirem após normalizar."""
    mapa = {}
    for nome in colunas:
        chave = normalizar_nome(nome)
        if chave in mapa:
            raise ValueError(f"Colunas duplicadas após normalização: {mapa[chave]!r} e {nome!r}")
        mapa[chave] = nome
    return mapa


def _bytes_iniciais(caminho, n=1 << 20):
    s = str(caminho).lower()
    if s.endswith(".zip"):
        import zipfile
        with zipfile.ZipFile(caminho) as z:
            membros = [m for m in z.namelist() if not m.endswith("/")]
            if len(membros) != 1:
                raise ValueError(f"{caminho}: o zip deve conter exatamente 1 arquivo, tem {membros}")
            with z.open(membros[0]) as f:
                return f.read(n)
    abrir = gzip.open if s.endswith(".gz") else open
    with abrir(caminho, "rb") as f:
        return f.read(n)


def _codificacao_csv(caminho):
    """UTF-8 se o início do arquivo decodifica sem erro; senão latin1 (padrão antigo do DATASUS)."""
    try:
        codecs.getincrementaldecoder("utf-8")().decode(_bytes_iniciais(caminho), final=False)
        return "utf-8"
    except UnicodeDecodeError:
        return "latin1"


def _separador_csv(caminho):
    amostra = _bytes_iniciais(caminho, 16384).decode(_codificacao_csv(caminho), errors="replace")
    try:
        return csv.Sniffer().sniff(amostra, delimiters=",;\t|").delimiter
    except csv.Error:
        return ";" if amostra.count(";") > amostra.count(",") else ","


def _tipo_arquivo(caminho):
    s = str(caminho).lower()
    if s.endswith(".dbf"):
        return "dbf"
    if s.endswith(".parquet"):
        return "parquet"
    if s.endswith((".csv", ".csv.gz", ".csv.zip", ".zip", ".txt")):
        return "csv"
    raise ValueError(f"Formato não suportado: {caminho}")


def _ler_lotes_brutos(caminho, tamanho_lote):
    """Gera DataFrames de strings com nomes canônicos, apenas com COLUNAS_LIDAS presentes."""
    tipo = _tipo_arquivo(caminho)
    if tipo == "dbf":
        from dbfread import DBF
        tabela = DBF(str(caminho), load=False, encoding="latin1", char_decode_errors="ignore")
        mapa = mapear_colunas(tabela.field_names)
        presentes = [c for c in COLUNAS_LIDAS if c in mapa]
        lote = []
        for reg in tabela:
            lote.append({c: (None if reg.get(mapa[c]) is None else str(reg.get(mapa[c])))
                         for c in presentes})
            if len(lote) >= tamanho_lote:
                yield pd.DataFrame.from_records(lote, columns=presentes).astype("string")
                lote = []
        if lote:
            yield pd.DataFrame.from_records(lote, columns=presentes).astype("string")
    elif tipo == "parquet":
        import pyarrow.parquet as pq
        pf = pq.ParquetFile(caminho)
        mapa = mapear_colunas(pf.schema_arrow.names)
        presentes = [c for c in COLUNAS_LIDAS if c in mapa]
        for b in pf.iter_batches(batch_size=tamanho_lote, columns=[mapa[c] for c in presentes]):
            df = b.to_pandas().astype("string")
            df.columns = presentes
            yield df
    else:
        sep, cod = _separador_csv(caminho), _codificacao_csv(caminho)
        cab = pd.read_csv(caminho, sep=sep, encoding=cod, nrows=0).columns
        mapa = mapear_colunas(cab)
        presentes = [c for c in COLUNAS_LIDAS if c in mapa]
        for df in pd.read_csv(caminho, sep=sep, encoding=cod, dtype="string",
                              usecols=[mapa[c] for c in presentes], chunksize=tamanho_lote,
                              keep_default_na=False, na_values=[""]):
            yield df.rename(columns={mapa[c]: c for c in presentes})[presentes]


def _colunas_arquivo(caminho):
    """Nomes canônicos de COLUNAS_LIDAS presentes no arquivo (só lê o cabeçalho)."""
    tipo = _tipo_arquivo(caminho)
    if tipo == "dbf":
        from dbfread import DBF
        nomes = DBF(str(caminho), load=False).field_names
    elif tipo == "parquet":
        import pyarrow.parquet as pq
        nomes = pq.ParquetFile(caminho).schema_arrow.names
    else:
        nomes = pd.read_csv(caminho, sep=_separador_csv(caminho), encoding=_codificacao_csv(caminho),
                            nrows=0).columns
    mapa = mapear_colunas(nomes)
    return [c for c in COLUNAS_LIDAS if c in mapa]


def converter_para_parquet(cfg: Config, pasta_cache="cache"):
    """Converte só as colunas necessárias para Parquet (strings). Reaproveita se o arquivo de
    origem tiver a mesma impressão digital. Retorna (caminho_parquet, colunas_presentes)."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    imp = impressao_dados(cfg)
    pasta = Path(pasta_cache) / hashlib.sha256(json.dumps(imp).encode()).hexdigest()[:12]
    pasta.mkdir(parents=True, exist_ok=True)
    destino, meta = pasta / "base.parquet", pasta / "base.json"
    if destino.exists() and meta.exists():
        info = json.loads(meta.read_text())
        if info["impressao"] == imp and info.get("versao_codigo") == VERSAO_CODIGO:
            return destino, info["colunas"]
    # união das colunas presentes em todos os arquivos (anos diferentes podem variar)
    por_arquivo = {a: _colunas_arquivo(a) for a in cfg.arquivos}
    for a, cols in por_arquivo.items():
        faltam = {"EVOLUCAO", "CLASSI_FIN"} - set(cols)
        if faltam:
            raise ValueError(f"Faltam colunas obrigatórias em {a}: {faltam}")
    colunas = [c for c in COLUNAS_LIDAS if any(c in v for v in por_arquivo.values())] + ["ARQUIVO"]
    esquema = pa.schema([(c, pa.string()) for c in colunas])
    n, linhas_por_arquivo = 0, {}
    t0 = time.perf_counter()
    with pq.ParquetWriter(destino, esquema) as escritor:
        for a in cfg.arquivos:
            linhas_por_arquivo[Path(a).name] = 0
            for lote in _ler_lotes_brutos(a, cfg.tamanho_lote):
                lote = lote.reindex(columns=colunas).astype("string")
                lote["ARQUIVO"] = Path(a).name
                tabela = pa.Table.from_pandas(lote.astype(object).where(lote.notna(), None),
                                              schema=esquema, preserve_index=False)
                escritor.write_table(tabela)
                n += len(lote)
                linhas_por_arquivo[Path(a).name] += len(lote)
    meta.write_text(json.dumps({"impressao": imp, "colunas": colunas, "linhas": n,
                                "linhas_por_arquivo": linhas_por_arquivo,
                                "versao_codigo": VERSAO_CODIGO,
                                "segundos": round(time.perf_counter() - t0, 1)}, indent=2))
    return destino, colunas


URL_SINAN_DENGUE = ("https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/"
                    "SINAN/Dengue/csv/DENGBR{aa}.csv.zip")


def baixar_sinan_dengue(anos, pasta="dados_brutos", url_modelo=URL_SINAN_DENGUE, forcar=False,
                        tentativas=3):
    """Baixa DENGBRaa.csv.zip do portal de dados abertos do Ministério da Saúde (um por ano).

    - Não baixa de novo se o arquivo já existe (use forcar=True para atualizar).
    - Baixa para `.part` e só renomeia depois de conferir tamanho e integridade do zip,
      então um download interrompido nunca vira arquivo "válido".
    - Registra URL, data de acesso, tamanho e SHA-256 em `pasta/downloads.json` (para citar no
      relatório: os arquivos do ano corrente são atualizados pelo Ministério).
    O CSV continua compactado: o pipeline lê o .zip diretamente.
    """
    import urllib.request
    import zipfile
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    arq_log = pasta / "downloads.json"
    log = json.loads(arq_log.read_text()) if arq_log.exists() else {}
    caminhos = []
    for ano in anos:
        url = url_modelo.format(aa=str(ano)[-2:], ano=ano)
        destino = pasta / url.rstrip("/").split("/")[-1]
        if destino.exists() and not forcar:
            caminhos.append(str(destino))
            continue
        parcial = destino.with_name(destino.name + ".part")
        for tentativa in range(1, tentativas + 1):
            try:
                with urllib.request.urlopen(url, timeout=120) as r, open(parcial, "wb") as f:
                    total = int(r.headers.get("Content-Length") or 0)
                    baixado, t0 = 0, time.perf_counter()
                    while True:
                        bloco = r.read(1 << 20)
                        if not bloco:
                            break
                        f.write(bloco)
                        baixado += len(bloco)
                        if total:
                            print(f"{destino.name}: {baixado / 1e6:,.0f} de {total / 1e6:,.0f} MB "
                                  f"({100 * baixado / total:.0f}%)", end="\r")
                if total and baixado != total:
                    raise IOError(f"download incompleto: {baixado} de {total} bytes")
                with zipfile.ZipFile(parcial) as z:
                    if z.testzip() is not None:
                        raise IOError("zip corrompido")
                    membros = z.namelist()
                break
            except Exception as e:  # noqa: BLE001
                parcial.unlink(missing_ok=True)
                if tentativa == tentativas:
                    raise RuntimeError(f"Falha ao baixar {url}: {e}. Se persistir, baixe pelo navegador "
                                       f"e salve como {destino}.") from e
                print(f"\n{destino.name}: tentativa {tentativa} falhou ({e}); tentando de novo...")
                time.sleep(5 * tentativa)
        parcial.replace(destino)
        log[destino.name] = {"url": url, "acessado_em": time.strftime("%Y-%m-%d %H:%M:%S"),
                             "bytes": destino.stat().st_size, "sha256": _sha256_arquivo(destino),
                             "conteudo_zip": membros}
        arq_log.write_text(json.dumps(log, indent=2, ensure_ascii=False))
        print(f"\n{destino.name}: ok ({destino.stat().st_size / 1e6:,.0f} MB em "
              f"{time.perf_counter() - t0:.0f} s)")
        caminhos.append(str(destino))
    return tuple(caminhos)


def iterar_parquet(caminho, tamanho_lote=200_000, colunas=None):
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(caminho)
    for b in pf.iter_batches(batch_size=tamanho_lote, columns=colunas):
        yield b.to_pandas().astype("string")


# ---------------------------------------------------------------------------
# 4. Codificação
# ---------------------------------------------------------------------------
def codificar_inteiro(s: pd.Series) -> pd.Series:
    """'1', ' 1 ', '1.0', '1,0' -> 1; resto -> <NA>."""
    s = s.astype("string").str.strip().str.replace(",", ".", regex=False)
    num = pd.to_numeric(s, errors="coerce")
    inteiro = num.where(np.isclose(num, np.round(num)))
    return inteiro.round().astype("Int64")


def codificar_sim_nao(s: pd.Series) -> pd.Series:
    """Dicionário: 1=Sim, 2=Não. Outros códigos (inclusive 9) e vazios ficam NaN."""
    v = codificar_inteiro(s)
    return v.map({1: 1.0, 2: 0.0}).astype("float32")


def detectar_formato_idade(s: pd.Series) -> str:
    """'sinan' (4 dígitos: unidade + valor, ex. 4025 = 25 anos) ou 'anos'."""
    v = pd.to_numeric(s.astype("string").str.strip(), errors="coerce").dropna()
    if len(v) == 0:
        return "sinan"
    return "sinan" if (v >= 1000).mean() > 0.5 else "anos"


def decodificar_idade(s: pd.Series, formato: str = "sinan") -> pd.Series:
    v = pd.to_numeric(s.astype("string").str.strip(), errors="coerce").astype(float)
    if formato == "anos":
        anos = v
    else:
        unidade, valor = np.floor(v / 1000), np.mod(v, 1000)
        fator = pd.Series(unidade, index=s.index).map(
            {1: 1 / (24 * 365.25), 2: 1 / 365.25, 3: 1 / 12, 4: 1.0})
        anos = valor * fator
    anos = anos.where((anos >= 0) & (anos <= 120))
    return anos.astype("float32")


def codificar_sexo(s: pd.Series) -> pd.Series:
    return s.astype("string").str.strip().str.upper().map({"M": 1.0, "F": 0.0}).astype("float32")


def codificar_gestante(s: pd.Series) -> pd.Series:
    """1–4 = gestante (trimestre/IG ignorada); 5 = não; 6 = não se aplica; 9 = ignorado."""
    v = codificar_inteiro(s)
    return v.map({1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0, 5: 0.0, 6: 0.0}).astype("float32")


_FORMATOS_DATA = ["%Y-%m-%d", "%Y%m%d", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S"]


def codificar_data(s: pd.Series) -> pd.Series:
    """Escolhe o formato que converte mais valores; datas fora de 2000–hoje viram NaT."""
    s = s.astype("string").str.strip()
    melhor, n_melhor = None, -1
    for fmt in _FORMATOS_DATA:
        d = pd.to_datetime(s, format=fmt, errors="coerce")
        if d.notna().sum() > n_melhor:
            melhor, n_melhor = d, d.notna().sum()
    hoje = pd.Timestamp.today().normalize()
    return melhor.where((melhor >= "2000-01-01") & (melhor <= hoje))


# ---------------------------------------------------------------------------
# 5. Auditoria e coorte
# ---------------------------------------------------------------------------
def auditar_por_arquivo(caminho_parquet, tamanho_lote=200_000):
    """EVOLUCAO por arquivo (ano): mostra se o ano mais recente tem desfechos ainda em aberto."""
    tabela = None
    for lote in iterar_parquet(caminho_parquet, tamanho_lote, ["EVOLUCAO", "ARQUIVO"]):
        evo = codificar_inteiro(lote["EVOLUCAO"]).astype("string").fillna("ausente")
        ct = pd.crosstab(lote["ARQUIVO"].rename("ARQUIVO"), evo.rename("EVOLUCAO"))
        tabela = ct if tabela is None else tabela.add(ct, fill_value=0)
    tabela = tabela.fillna(0).astype(int)
    pct = tabela.div(tabela.sum(axis=1), axis=0) * 100
    pct.columns = [f"{c}_%" for c in pct.columns]
    return pd.concat([tabela, pct.round(2)], axis=1)


def auditar(caminho_parquet, tamanho_lote=200_000):
    """Contagens de EVOLUCAO × CLASSI_FIN em toda a base (inclui ausentes)."""
    tabela = None
    for lote in iterar_parquet(caminho_parquet, tamanho_lote, ["EVOLUCAO", "CLASSI_FIN"]):
        evo = codificar_inteiro(lote["EVOLUCAO"]).astype("string").fillna("ausente")
        cla = codificar_inteiro(lote["CLASSI_FIN"]).astype("string").fillna("ausente")
        ct = pd.crosstab(cla.rename("CLASSI_FIN"), evo.rename("EVOLUCAO"))
        tabela = ct if tabela is None else tabela.add(ct, fill_value=0)
    tabela = tabela.fillna(0).astype(int)
    alertas = []
    antigas = [i for i in tabela.index if i in {str(c) for c in CLASSIFICACAO_ANTIGA}]
    n_antiga = int(tabela.loc[antigas].values.sum()) if antigas else 0
    if n_antiga / max(tabela.values.sum(), 1) > 0.01:
        alertas.append(f"{n_antiga} registros com classificação antiga (1–4, pré-2014). "
                       "O filtro 10–12 os descartaria: confira o ano da base.")
    return tabela, alertas


def construir_coorte(caminho_parquet, cfg: Config):
    """Retorna (coorte codificada, fluxograma de exclusões, formato_idade)."""
    # formato de idade decidido uma vez, numa amostra do início do arquivo
    primeiro = next(iterar_parquet(caminho_parquet, cfg.tamanho_lote))
    formato_idade = detectar_formato_idade(primeiro["NU_IDADE_N"]) \
        if "NU_IDADE_N" in primeiro else None
    fluxo = {k: 0 for k in ["total", "fora_da_classificacao", "evolucao_3_outras_causas",
                            "evolucao_4_em_investigacao", "evolucao_9_ignorado",
                            "evolucao_ausente_ou_invalida", "sem_data", "incluidos"]}
    partes, deslocamento = [], 0
    rotulos_validos = {1: 0, 2: 1} | ({4: 1} if cfg.evolucao4_como_obito else {})
    for lote in iterar_parquet(caminho_parquet, cfg.tamanho_lote):
        n = len(lote)
        fluxo["total"] += n
        evo = codificar_inteiro(lote["EVOLUCAO"])
        cla = codificar_inteiro(lote["CLASSI_FIN"])
        na_coorte = cla.isin(cfg.classes_coorte).fillna(False).to_numpy(bool)
        fluxo["fora_da_classificacao"] += int((~na_coorte).sum())
        e = evo[na_coorte]
        fluxo["evolucao_3_outras_causas"] += int((e == 3).sum())
        if not cfg.evolucao4_como_obito:
            fluxo["evolucao_4_em_investigacao"] += int((e == 4).sum())
        fluxo["evolucao_9_ignorado"] += int((e == 9).sum())
        fluxo["evolucao_ausente_ou_invalida"] += int((~e.isin([1, 2, 3, 4, 9]).fillna(False)).sum())
        rotulo = evo.map(rotulos_validos)
        manter = na_coorte & rotulo.notna().to_numpy(bool)
        sub = lote.loc[manter]
        out = pd.DataFrame(index=sub.index)
        out["id_linha"] = (np.arange(n)[manter] + deslocamento).astype("int64")
        out["obito"] = rotulo[manter].astype("int8")
        out["classi_fin"] = cla[manter].astype("int16")
        d = codificar_data(sub["DT_SIN_PRI"]) if "DT_SIN_PRI" in sub else pd.Series(pd.NaT, index=sub.index)
        if "DT_NOTIFIC" in sub:
            d = d.fillna(codificar_data(sub["DT_NOTIFIC"]))
        out["data_ref"] = d
        out["idade_anos"] = decodificar_idade(sub["NU_IDADE_N"], formato_idade) \
            if "NU_IDADE_N" in sub else np.float32(np.nan)
        out["sexo_masc"] = codificar_sexo(sub["CS_SEXO"]) if "CS_SEXO" in sub else np.float32(np.nan)
        out["gestante"] = codificar_gestante(sub["CS_GESTANT"]) if "CS_GESTANT" in sub else np.float32(np.nan)
        for c in SINTOMAS + COMORBIDADES + ALARME:
            out[c] = codificar_sim_nao(sub[c]) if c in sub else np.float32(np.nan)
        sem_data = out["data_ref"].isna()
        fluxo["sem_data"] += int(sem_data.sum())
        partes.append(out.loc[~sem_data])
        deslocamento += n
    coorte = pd.concat(partes, ignore_index=True)
    fluxo["incluidos"] = int(len(coorte))
    fluxo["obitos_incluidos"] = int(coorte["obito"].sum())
    fluxo["curas_incluidas"] = int((coorte["obito"] == 0).sum())
    colunas_vazias = [c for c in CONJUNTOS["B2_retrospectivo"] if coorte[c].isna().all()]
    return coorte, fluxo, formato_idade, colunas_vazias


def atributos_disponiveis(conjunto: str, coorte_ou_colunas_vazias) -> list:
    vazias = set(coorte_ou_colunas_vazias)
    return [c for c in CONJUNTOS[conjunto] if c not in vazias]


def ausencia_por_classe(df: pd.DataFrame, colunas) -> pd.DataFrame:
    """% ausente entre óbitos e curas, com diferença e IC 95% (aprox. normal)."""
    linhas = []
    for c in colunas:
        a1 = df.loc[df.obito == 1, c].isna()
        a0 = df.loc[df.obito == 0, c].isna()
        p1, p0 = a1.mean(), a0.mean()
        ep = np.sqrt(p1 * (1 - p1) / max(len(a1), 1) + p0 * (1 - p0) / max(len(a0), 1))
        linhas.append({"atributo": c, "ausente_obitos_%": 100 * p1, "ausente_curas_%": 100 * p0,
                       "diferenca_pp": 100 * (p1 - p0), "ic95_inf_pp": 100 * (p1 - p0 - 1.96 * ep),
                       "ic95_sup_pp": 100 * (p1 - p0 + 1.96 * ep)})
    return pd.DataFrame(linhas).sort_values("diferenca_pp", ascending=False, key=abs)


def ausencia_por_classificacao(caminho_parquet, cfg: Config) -> pd.DataFrame:
    """% de campos ausentes por CLASSI_FIN (10, 11, 12), em toda a base. Documenta o vazamento do B2:
    pelo dicionário, ALRM_* só existem para 11/12. Sintomas e comorbidades deveriam ser parecidos."""
    cols = SINTOMAS + COMORBIDADES + ALARME
    n, aus = {}, {}
    for lote in iterar_parquet(caminho_parquet, cfg.tamanho_lote):
        cla = codificar_inteiro(lote["CLASSI_FIN"])
        for k in (10, 11, 12, 13):
            sel = (cla == k).fillna(False).to_numpy(bool)
            if not sel.any():
                continue
            n[k] = n.get(k, 0) + int(sel.sum())
            for c in cols:
                v = int(codificar_sim_nao(lote.loc[sel, c]).isna().sum()) if c in lote else int(sel.sum())
                aus[(c, k)] = aus.get((c, k), 0) + v
    linhas = []
    for c in cols:
        linha = {"campo": c, "grupo": "alarme" if c in ALARME else ("sintoma" if c in SINTOMAS else "comorbidade")}
        for k in sorted(n):
            linha[f"ausente_%_classe_{k}"] = 100 * aus[(c, k)] / n[k]
        linhas.append(linha)
    tab = pd.DataFrame(linhas)
    tab.attrs["n_por_classe"] = n
    return tab


def comparar_incluidos_excluidos(caminho_parquet, cfg: Config, formato_idade) -> pd.DataFrame:
    """Casos da coorte (CLASSI_FIN da coorte) incluídos × excluídos por motivo de evolução.
    Mostra se a exclusão de desfechos ausentes/ignorados seleciona um perfil diferente."""
    rotulos = {1: 0, 2: 1} | ({4: 1} if cfg.evolucao4_como_obito else {})
    acc = {}
    def grupo_de(e):
        return np.select([e.isin(list(rotulos)).fillna(False).to_numpy(bool), (e == 3).fillna(False).to_numpy(bool),
                          (e == 4).fillna(False).to_numpy(bool)],
                         ["incluido (evolucao 1/2)", "excluido: 3 (outras causas)", "excluido: 4 (em investigacao)"],
                         "excluido: 9/0/ausente")
    for lote in iterar_parquet(caminho_parquet, cfg.tamanho_lote):
        cla = codificar_inteiro(lote["CLASSI_FIN"])
        sel = cla.isin(cfg.classes_coorte).fillna(False).to_numpy(bool)
        sub = lote.loc[sel]
        if sub.empty:
            continue
        g = grupo_de(codificar_inteiro(sub["EVOLUCAO"]))
        feats = pd.DataFrame({"grupo": g}, index=sub.index)
        feats["idade_anos"] = decodificar_idade(sub["NU_IDADE_N"], formato_idade) if "NU_IDADE_N" in sub else np.nan
        feats["sexo_masc"] = codificar_sexo(sub["CS_SEXO"]) if "CS_SEXO" in sub else np.nan
        d = codificar_data(sub["DT_SIN_PRI"]) if "DT_SIN_PRI" in sub else pd.Series(pd.NaT, index=sub.index)
        feats["ano"] = d.dt.year
        for c in COMORBIDADES:
            feats[c] = codificar_sim_nao(sub[c]) if c in sub else np.nan
        feats["sintomas_ausentes_%"] = np.mean([codificar_sim_nao(sub[c]).isna() for c in SINTOMAS if c in sub], axis=0) * 100
        for gname, bloco in feats.groupby("grupo"):
            a = acc.setdefault(gname, {"n": 0, "soma": {}, "cont": {}, "anos": {}})
            a["n"] += len(bloco)
            for c in ["idade_anos", "sexo_masc", "sintomas_ausentes_%"] + COMORBIDADES:
                v = bloco[c].astype(float)
                a["soma"][c] = a["soma"].get(c, 0.0) + float(v.sum(skipna=True))
                a["cont"][c] = a["cont"].get(c, 0) + int(v.notna().sum())
            for ano, q in bloco["ano"].value_counts().items():
                a["anos"][int(ano)] = a["anos"].get(int(ano), 0) + int(q)
    linhas = []
    for gname, a in sorted(acc.items()):
        linha = {"grupo": gname, "n": a["n"]}
        for c in ["idade_anos", "sexo_masc", "sintomas_ausentes_%"] + COMORBIDADES:
            m = a["soma"][c] / a["cont"][c] if a["cont"][c] else np.nan
            nome = {"idade_anos": "idade_media", "sexo_masc": "masculino_%",
                    "sintomas_ausentes_%": "sintomas_ausentes_%"}.get(c, f"{c}_%")
            linha[nome] = m if c in ("idade_anos", "sintomas_ausentes_%") else 100 * m
        tot = sum(a["anos"].values())
        for ano in sorted(a["anos"]):
            linha[f"ano_{ano}_%"] = 100 * a["anos"][ano] / tot
        linhas.append(linha)
    return pd.DataFrame(linhas)


def auditar_datas(caminho_parquet, cfg: Config):
    """Datas da coorte (CLASSI_FIN da coorte, EVOLUCAO rotulada) por arquivo de origem.
    Retorna (resumo por arquivo, arquivo × ano da data de referência). Somente leitura.
    Verifica: DT_SIN_PRI ausente (usa DT_NOTIFIC), sintomas depois da notificação, intervalo
    sintomas→notificação e registros com data de referência em 2026."""
    rotulos = [1, 2] + ([4] if cfg.evolucao4_como_obito else [])
    acc, anos = {}, {}
    for lote in iterar_parquet(caminho_parquet, cfg.tamanho_lote):
        cla, evo = codificar_inteiro(lote["CLASSI_FIN"]), codificar_inteiro(lote["EVOLUCAO"])
        sel = (cla.isin(cfg.classes_coorte) & evo.isin(rotulos)).fillna(False).to_numpy(bool)
        sub = lote.loc[sel]
        if sub.empty:
            continue
        sp = codificar_data(sub["DT_SIN_PRI"]) if "DT_SIN_PRI" in sub else pd.Series(pd.NaT, index=sub.index)
        nt = codificar_data(sub["DT_NOTIFIC"]) if "DT_NOTIFIC" in sub else pd.Series(pd.NaT, index=sub.index)
        ref = sp.fillna(nt)
        arq = sub["ARQUIVO"] if "ARQUIVO" in sub else pd.Series("?", index=sub.index)
        gap = (nt - sp).dt.days
        for nome, i in arq.groupby(arq).groups.items():
            a = acc.setdefault(nome, {"registros": 0, "sin_pri_ausente_usa_notific": 0, "sem_data": 0,
                                      "sintomas_depois_da_notificacao": 0, "ref_em_2026": 0,
                                      "ref_min": None, "ref_max": None, "notific_max": None, "gaps": []})
            a["registros"] += len(i)
            a["sin_pri_ausente_usa_notific"] += int((sp[i].isna() & nt[i].notna()).sum())
            a["sem_data"] += int(ref[i].isna().sum())
            a["sintomas_depois_da_notificacao"] += int((gap[i] < 0).sum())
            a["ref_em_2026"] += int((ref[i] >= "2026-01-01").sum())
            for chave, serie, fn in [("ref_min", ref[i], min), ("ref_max", ref[i], max), ("notific_max", nt[i], max)]:
                v = getattr(serie, "min" if fn is min else "max")()
                if pd.notna(v):
                    a[chave] = v if a[chave] is None else fn(a[chave], v)
            g = gap[i].dropna()
            if len(g):
                a["gaps"].append(g.sample(min(len(g), 20_000), random_state=0).to_numpy())
            for ano, q in ref[i].dt.year.value_counts().items():
                anos[(nome, int(ano))] = anos.get((nome, int(ano)), 0) + int(q)
    linhas = []
    for nome, a in sorted(acc.items()):
        g = np.concatenate(a["gaps"]) if a["gaps"] else np.array([np.nan])
        linhas.append({"arquivo": nome, "registros": a["registros"],
                       "sin_pri_ausente_usa_notific": a["sin_pri_ausente_usa_notific"], "sem_data": a["sem_data"],
                       "sintomas_depois_da_notificacao": a["sintomas_depois_da_notificacao"],
                       "ref_em_2026": a["ref_em_2026"], "ref_min": a["ref_min"], "ref_max": a["ref_max"],
                       "notificacao_max": a["notific_max"],
                       "dias_sintomas_ate_notificacao_mediana": float(np.nanmedian(g)),
                       "dias_sintomas_ate_notificacao_p95": float(np.nanpercentile(g, 95))})
    cruz = pd.Series(anos).rename_axis(["arquivo", "ano_ref"]).unstack(fill_value=0) if anos else pd.DataFrame()
    return pd.DataFrame(linhas), cruz


def metricas_subgrupos(df: pd.DataFrame, p, B=500, semente=0, min_eventos=10) -> pd.DataFrame:
    """AUC (IC 95% bootstrap), calibração e risco médio por sexo, faixa etária e trimestre.
    Subgrupos com menos de `min_eventos` óbitos ou curas ficam sem AUC."""
    from sklearn.metrics import roc_auc_score
    y, w, p = df["obito"].to_numpy(), df["peso"].to_numpy(float), np.asarray(p, float)
    grupos = {
        "sexo": df["sexo_masc"].map({1.0: "masculino", 0.0: "feminino"}),
        "faixa_etaria": pd.cut(df["idade_anos"], [-0.1, 19.999, 39.999, 59.999, 79.999, 200],
                               labels=["0-19", "20-39", "40-59", "60-79", "80+"]).astype("string"),
        "trimestre": df["data_ref"].dt.to_period("Q").astype("string"),
    }
    rng = np.random.default_rng(semente)
    linhas = []
    for var, rot in grupos.items():
        rot = rot.astype(object).where(rot.notna(), None)   # NA (idade/sexo ausentes) fica fora de todo subgrupo
        for valor in pd.Series(rot).dropna().unique():
            m = (rot == valor).fillna(False).to_numpy(bool)
            yy, ww, pp = y[m], w[m], p[m]
            n1, n0 = int((yy == 1).sum()), int((yy == 0).sum())
            linha = {"variavel": var, "subgrupo": str(valor), "obitos": n1, "curas_amostra": n0,
                     "prevalencia_%": 100 * np.average(yy, weights=ww) if len(yy) else np.nan,
                     "risco_medio_previsto_%": 100 * np.average(pp, weights=ww) if len(yy) else np.nan}
            if n1 >= min_eventos and n0 >= min_eventos:
                linha["auc"] = roc_auc_score(yy, pp, sample_weight=ww)
                i1, i0 = np.flatnonzero(yy == 1), np.flatnonzero(yy == 0)
                bs = []
                for _ in range(B):
                    idx = np.concatenate([rng.choice(i1, len(i1)), rng.choice(i0, len(i0))])
                    bs.append(roc_auc_score(yy[idx], pp[idx], sample_weight=ww[idx]))
                linha["auc_ic95_inf"], linha["auc_ic95_sup"] = np.percentile(bs, [2.5, 97.5])
                linha["calib_in_the_large"], linha["inclinacao_calibracao"] = calibracao_logistica(yy, pp, ww)
            linhas.append(linha)
    return pd.DataFrame(linhas).sort_values(["variavel", "subgrupo"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 6. Partição temporal e amostragem com pesos
# ---------------------------------------------------------------------------
def particionar_temporal(coorte: pd.DataFrame, cfg: Config):
    """Retorna (partição, (corte1, corte2)). Com um único corte, corte2 é None e o período após
    o corte é sorteado em validação/teste, estratificado por óbito (semente_amostragem)."""
    datas = coorte["data_ref"]
    if cfg.cortes_temporais is not None and len(cfg.cortes_temporais) == 1:
        corte1 = pd.Timestamp(cfg.cortes_temporais[0])
        particao = pd.Series(np.where(datas < corte1, "treino", "teste"), index=coorte.index,
                             name="particao", dtype=object)
        rng = np.random.default_rng(cfg.semente_amostragem + 1)
        for classe in (0, 1):
            idx = coorte.index[(datas >= corte1) & (coorte["obito"] == classe)]
            n_val = int(round(len(idx) * cfg.frac_validacao_pos_corte))
            particao.loc[rng.permutation(idx)[:n_val]] = "validacao"
        if not ((particao == "treino").any() and (particao == "teste").any()):
            raise ValueError("O corte deixa treino ou avaliação vazio: confira as datas.")
        return particao, (corte1, None)
    if cfg.cortes_temporais is not None:
        corte1, corte2 = (pd.Timestamp(c) for c in cfg.cortes_temporais)
    else:
        corte1 = datas.quantile(cfg.frac_treino).normalize()
        corte2 = datas.quantile(cfg.frac_treino + cfg.frac_validacao).normalize()
    if not corte1 < corte2:
        raise ValueError("Cortes temporais coincidem: período curto demais para 3 partições.")
    particao = np.where(datas < corte1, "treino", np.where(datas < corte2, "validacao", "teste"))
    return pd.Series(particao, index=coorte.index, name="particao"), (corte1, corte2)


def amostrar_particoes(coorte: pd.DataFrame, particao: pd.Series, cfg: Config):
    """Treino: todos os óbitos + curas na razão configurada. Validação/teste: todos os óbitos
    + até `max_curas_avaliacao` curas. Toda linha leva `peso` = 1/probabilidade de seleção,
    o que permite estimar métricas com a prevalência real.

    Também devolve `treino_razoes`: óbitos do treino + curas numa ordem aleatória (`ordem_cura`).
    As amostras 1:r são os prefixos dessa ordem, portanto ANINHADAS (1:1 ⊂ 1:10 ⊂ 1:50), e a amostra
    1:`razao_curas_por_obito_treino` é exatamente a do treino principal."""
    rng = np.random.default_rng(cfg.semente_amostragem)
    partes, resumo, treino_razoes = [], [], None
    for nome in ["treino", "validacao", "teste"]:
        bloco = coorte[particao == nome]
        ob, cu = bloco[bloco.obito == 1], bloco[bloco.obito == 0]
        ordem = rng.permutation(len(cu))
        alvo = len(ob) * cfg.razao_curas_por_obito_treino if nome == "treino" else cfg.max_curas_avaliacao
        n_cu = int(min(len(cu), alvo))
        idx = ordem[:n_cu]
        if nome == "treino" and cfg.razoes_sensibilidade:
            n_max = int(min(len(cu), len(ob) * max(cfg.razoes_sensibilidade)))
            ext = cu.iloc[ordem[:n_max]].copy()
            ext["ordem_cura"] = np.arange(n_max)
            treino_razoes = pd.concat([ob.assign(ordem_cura=-1), ext], ignore_index=True)
        cu_s = cu.iloc[np.sort(idx)].copy()
        cu_s["peso"] = len(cu) / n_cu if n_cu else 0.0
        ob_s = ob.copy()
        ob_s["peso"] = 1.0
        s = pd.concat([ob_s, cu_s]).assign(particao=nome)
        partes.append(s)
        resumo.append({"particao": nome, "inicio": bloco.data_ref.min(), "fim": bloco.data_ref.max(),
                       "obitos_populacao": len(ob), "curas_populacao": len(cu),
                       "prevalencia_populacao_%": 100 * len(ob) / max(len(bloco), 1),
                       "obitos_amostra": len(ob_s), "curas_amostra": n_cu,
                       "prevalencia_amostra_%": 100 * len(ob_s) / max(len(s), 1)})
    amostras = pd.concat(partes, ignore_index=True)
    return amostras, pd.DataFrame(resumo), treino_razoes


def selecionar_razao(treino_razoes: pd.DataFrame, razao: int) -> pd.DataFrame:
    """Treino com todos os óbitos + as primeiras `razao × óbitos` curas da ordem aleatória."""
    n_ob = int((treino_razoes.obito == 1).sum())
    manter = (treino_razoes.obito == 1) | (treino_razoes.ordem_cura < razao * n_ob)
    return treino_razoes[manter].reset_index(drop=True)


def prevalencias_por_razao(treino_razoes: pd.DataFrame, razoes) -> dict:
    return {str(r): float((d := selecionar_razao(treino_razoes, r)).obito.mean()) for r in razoes}


# ---------------------------------------------------------------------------
# 7. Modelos (orçamento de busca IGUAL para todos) e treino
# ---------------------------------------------------------------------------
def espacos_busca():
    from scipy.stats import loguniform
    return {
        "logistica": {"C": loguniform(1e-3, 10)},
        "random_forest": {"n_estimators": [200, 400], "max_depth": [6, 10, None],
                          "min_samples_leaf": [5, 20, 50], "max_features": ["sqrt", 0.5]},
        "gradient_boosting": {"n_estimators": [100, 300, 600], "learning_rate": [0.03, 0.1],
                              "max_depth": [3, 4, 6], "min_child_weight": [1, 5, 20],
                              "subsample": [0.7, 1.0], "colsample_bytree": [0.7, 1.0]},
        "mlp": {"hidden_layer_sizes": [(32,), (64,), (64, 32), (128, 64)],
                "alpha": loguniform(1e-5, 1e-2), "learning_rate_init": [1e-3, 3e-3]},
    }


MODELOS = ["logistica", "random_forest", "gradient_boosting", "mlp"]
REPRESENTACOES = ["moda", "indicadores", "so_ausencia"]


def _indicadores_ausencia(X):
    return np.isnan(np.asarray(X, dtype=float)).astype(float)


def preprocessador(colunas, representacao):
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.preprocessing import FunctionTransformer
    if representacao == "so_ausencia":
        return FunctionTransformer(_indicadores_ausencia, feature_names_out="one-to-one")
    if representacao not in ("moda", "indicadores"):
        raise ValueError(representacao)
    ind = representacao == "indicadores"
    num = [c for c in colunas if c == "idade_anos"]
    bins = [c for c in colunas if c != "idade_anos"]
    tr = []
    if num:
        tr.append(("num", SimpleImputer(strategy="median", add_indicator=ind, keep_empty_features=True), num))
    if bins:
        tr.append(("bin", SimpleImputer(strategy="most_frequent", add_indicator=ind,
                                        keep_empty_features=True), bins))
    return ColumnTransformer(tr, remainder="drop")


def construir_modelo(nome, params, colunas, representacao, semente):
    """Sem class_weight: o único desvio de prevalência é a amostragem, corrigível exatamente (H3)."""
    from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    pre = preprocessador(colunas, representacao)
    if nome == "logistica":
        est = Pipeline([("pre", pre), ("esc", StandardScaler()),
                        ("m", LogisticRegression(max_iter=2000, random_state=semente, **params))])
    elif nome == "random_forest":
        est = Pipeline([("pre", pre), ("m", RandomForestClassifier(n_jobs=-1, random_state=semente, **params))])
    elif nome == "gradient_boosting":
        if implementacao_gb() == "xgboost":
            from xgboost import XGBClassifier
            m = XGBClassifier(tree_method="hist", n_jobs=-1, random_state=semente,
                              eval_metric="logloss", **params)
        else:
            m = HistGradientBoostingClassifier(
                max_iter=params["n_estimators"], learning_rate=params["learning_rate"],
                max_depth=params["max_depth"], min_samples_leaf=max(params["min_child_weight"], 1) * 5,
                early_stopping=False, random_state=semente)
        est = Pipeline([("pre", pre), ("m", m)])
    elif nome == "mlp":
        est = Pipeline([("pre", pre), ("esc", StandardScaler()),
                        ("m", MLPClassifier(batch_size=512, max_iter=200, early_stopping=True,
                                            n_iter_no_change=10, random_state=semente, **params))])
    else:
        raise ValueError(nome)
    return est


def custo_efetivo(est):
    """Custo consumido de fato (≠ orçamento máximo), como pedido no parecer da LTH."""
    m = est.named_steps["m"]
    if hasattr(m, "n_iter_"):
        it = m.n_iter_
        return int(np.max(it)) if np.ndim(it) else int(it)
    if hasattr(m, "n_estimators"):
        return int(m.n_estimators)
    return None


def corrigir_prevalencia(p, pi_amostra, pi_populacao):
    """Correção de prior (Elkan, 2001): leva probabilidades da amostra enriquecida à
    prevalência real sem alterar a ordenação (a AUC não muda)."""
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12)
    r1, r0 = pi_populacao / pi_amostra, (1 - pi_populacao) / (1 - pi_amostra)
    return p * r1 / (p * r1 + (1 - p) * r0)


def treinar_com_busca(nome, colunas, representacao, treino, validacao, semente, orcamento,
                      embaralhar_rotulos=False):
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import ParameterSampler
    ytr = treino["obito"].to_numpy()
    if embaralhar_rotulos:
        ytr = np.random.default_rng(10_000 + semente).permutation(ytr)
    Xtr, Xva = treino[colunas], validacao[colunas]
    yva, wva = validacao["obito"].to_numpy(), validacao["peso"].to_numpy()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        candidatos = list(ParameterSampler(espacos_busca()[nome], n_iter=orcamento, random_state=semente))
    melhor, historico, t_total = None, [], 0.0
    for params in candidatos:
        est = construir_modelo(nome, params, colunas, representacao, semente)
        t0 = time.perf_counter()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            est.fit(Xtr, ytr)
        dt = time.perf_counter() - t0
        t_total += dt
        auc = roc_auc_score(yva, est.predict_proba(Xva)[:, 1], sample_weight=wva)
        historico.append({"params": params, "auc_val": auc, "segundos": dt, "custo": custo_efetivo(est)})
        if melhor is None or auc > melhor[0]:
            melhor = (auc, est, params)
    return melhor[1], melhor[2], historico, t_total


def _params_json(params):
    return json.dumps({k: (list(v) if isinstance(v, tuple) else v) for k, v in params.items()},
                      sort_keys=True, default=float)


def chave_condicao(hipotese, modelo, conjunto, representacao, semente, embaralhar=False, razao=None):
    """`razao=None` = razão principal (chaves antigas continuam iguais)."""
    return (f"{hipotese}__{modelo}__{conjunto}__{representacao}{'__perm' if embaralhar else ''}"
            f"{f'__r{razao}' if razao is not None else ''}__s{semente}")


def params_de_json(texto) -> dict:
    d = json.loads(texto)
    if "hidden_layer_sizes" in d:
        d["hidden_layer_sizes"] = tuple(d["hidden_layer_sizes"])
    return d


def pi_amostra_treino(reg: "Registro", razao=None) -> float:
    if razao is None:
        return reg.metadados("prevalencias")["treino_amostra"]
    return reg.metadados("prevalencias_razao")[str(razao)]


def executar_condicao(reg: Registro, hipotese, modelo, conjunto, representacao, semente,
                      treino, validacao, colunas, embaralhar_rotulos=False, razao=None, params_fixos=None):
    """Treina (ou reaproveita, se já existe NESTE experimento) e registra métricas de validação.

    `razao`: treino com outra razão curas:óbito (H3b); `treino` deve ser a amostra dessa razão.
    `params_fixos`: sem busca; usa estes hiperparâmetros (isola o efeito da amostra)."""
    import joblib
    chave = chave_condicao(hipotese, modelo, conjunto, representacao, semente, embaralhar_rotulos, razao)
    res = reg.resultados()
    if len(res) and (res["chave"] == chave).any():
        return res[res["chave"] == chave].iloc[-1].to_dict()
    if params_fixos is None:
        est, params, hist, t_total = treinar_com_busca(modelo, colunas, representacao, treino, validacao,
                                                       semente, reg.cfg.orcamento_busca, embaralhar_rotulos)
        orcamento = reg.cfg.orcamento_busca
    else:
        params = params_fixos
        est = construir_modelo(modelo, params, colunas, representacao, semente)
        t0 = time.perf_counter()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            est.fit(treino[colunas], treino["obito"])
        t_total = time.perf_counter() - t0
        hist, orcamento = [{"params": params, "custo": custo_efetivo(est)}], 1
    joblib.dump(est, reg.pasta / "modelos" / f"{chave}.joblib")
    prev = reg.metadados("prevalencias")
    pi_s = pi_amostra_treino(reg, razao)
    bruta = est.predict_proba(validacao[colunas])[:, 1]
    yv, wv = validacao["obito"].to_numpy(), validacao["peso"].to_numpy()
    m = metricas(yv, corrigir_prevalencia(bruta, pi_s, prev["treino_populacao"]), wv)
    m["ece_bruta"] = ece_ponderado(yv, bruta, wv)
    linha = {"chave": chave, "hipotese": hipotese, "modelo": modelo, "conjunto": conjunto,
             "representacao": representacao, "rotulos_embaralhados": embaralhar_rotulos,
             "semente": semente, "n_atributos": len(colunas), "params": _params_json(params),
             "razao_treino": razao if razao is not None else reg.cfg.razao_curas_por_obito_treino,
             "linhas_treino": int(len(treino)), "busca": params_fixos is None,
             "orcamento_configs": orcamento, "segundos_busca": round(t_total, 2),
             "custo_efetivo_escolhido": hist[[h["params"] for h in hist].index(params)]["custo"],
             **{f"val_{k}": v for k, v in m.items()}}
    reg.registrar_resultado(linha)
    return linha


def carregar_modelo(reg: Registro, chave):
    import joblib
    return joblib.load(reg.pasta / "modelos" / f"{chave}.joblib")


# ---------------------------------------------------------------------------
# 8. Métricas ponderadas (prevalência real) e bootstrap
# ---------------------------------------------------------------------------
def ece_ponderado(y, p, w, n_bins=10):
    ordem = np.argsort(p)
    y, p, w = y[ordem], p[ordem], w[ordem]
    acum = np.cumsum(w) / w.sum()
    bins = np.minimum((acum * n_bins).astype(int), n_bins - 1)
    ece = 0.0
    for b in range(n_bins):
        s = bins == b
        if s.any():
            ece += w[s].sum() / w.sum() * abs(np.average(y[s], weights=w[s]) - np.average(p[s], weights=w[s]))
    return ece


def calibracao_logistica(y, p, w, iteracoes=50):
    """Calibration-in-the-large (intercepto com offset logit(p); 0 = ideal; > 0 = modelo subestima)
    e inclinação de calibração (coeficiente de logit(p); 1 = ideal; < 1 = previsões extremas demais).
    Regressões logísticas ponderadas resolvidas por Newton."""
    y, w = np.asarray(y, float), np.asarray(w, float)
    lp = np.log(np.clip(p, 1e-10, 1 - 1e-10) / (1 - np.clip(p, 1e-10, 1 - 1e-10)))
    sig = lambda z: 1 / (1 + np.exp(-np.clip(z, -35, 35)))
    a = 0.0
    for _ in range(iteracoes):
        m = sig(a + lp)
        g, h = np.sum(w * (y - m)), np.sum(w * m * (1 - m))
        if h <= 0:
            break
        a += g / h
        if abs(g / h) < 1e-10:
            break
    X = np.column_stack([np.ones_like(lp), lp])
    beta = np.array([0.0, 1.0])
    for _ in range(iteracoes):
        m = sig(X @ beta)
        g = X.T @ (w * (y - m))
        H = (X * (w * m * (1 - m))[:, None]).T @ X
        try:
            passo = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        beta += passo
        if np.max(np.abs(passo)) < 1e-10:
            break
    citl, incl = float(a), float(beta[1])
    # separação quase perfeita (ex.: B2 contaminado) faz Newton divergir: reporta NaN em vez de lixo
    return (citl if np.isfinite(citl) and abs(citl) < 50 else np.nan,
            incl if np.isfinite(incl) and abs(incl) < 50 else np.nan)


def metricas(y, p, w):
    from sklearn.metrics import average_precision_score, roc_auc_score
    y, p, w = np.asarray(y), np.asarray(p, float), np.asarray(w, float)
    citl, inclinacao = calibracao_logistica(y, p, w)
    return {"auc": roc_auc_score(y, p, sample_weight=w),
            "calib_in_the_large": citl, "inclinacao_calibracao": inclinacao,
            "pr_auc_pop": average_precision_score(y, p, sample_weight=w),
            "brier": float(np.average((p - y) ** 2, weights=w)),
            "ece": ece_ponderado(y, p, w),
            "risco_medio_previsto_%": 100 * float(np.average(p, weights=w)),
            "prevalencia_observada_%": 100 * float(np.average(y, weights=w))}


def limiar_para_sensibilidade(y, p, alvo=0.80):
    """Maior limiar com sensibilidade >= alvo (sensibilidade não depende dos pesos das curas)."""
    pos = np.sort(np.asarray(p)[np.asarray(y) == 1])[::-1]
    k = int(np.ceil(alvo * len(pos)))
    return float(pos[k - 1]) if k >= 1 else 1.0


def metricas_limiar(y, p, w, limiar):
    y, p, w = np.asarray(y), np.asarray(p), np.asarray(w, float)
    alerta = p >= limiar
    vp, fp = w[alerta & (y == 1)].sum(), w[alerta & (y == 0)].sum()
    fn, vn = w[~alerta & (y == 1)].sum(), w[~alerta & (y == 0)].sum()
    vpp = vp / (vp + fp) if vp + fp else np.nan
    return {"sensibilidade": vp / (vp + fn) if vp + fn else np.nan,
            "especificidade": vn / (vn + fp) if vn + fp else np.nan,
            "vpp": vpp, "alertas_por_obito_detectado": 1 / vpp if vpp else np.nan,
            "alertas_por_1000_casos": 1000 * (vp + fp) / w.sum()}


def bootstrap(y, w, previsoes: dict, funcao, contrastes=(), B=1000, semente=0):
    """Bootstrap estratificado por classe e PAREADO entre previsões (mesmos índices).
    `funcao(y, p, w) -> float`. `contrastes`: pares (a, b) para estimar a − b."""
    y, w = np.asarray(y), np.asarray(w, float)
    rng = np.random.default_rng(semente)
    i1, i0 = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
    est = {k: funcao(y, np.asarray(p), w) for k, p in previsoes.items()}
    amostras = {k: [] for k in previsoes}
    for _ in range(B):
        idx = np.concatenate([rng.choice(i1, len(i1)), rng.choice(i0, len(i0))])
        for k, p in previsoes.items():
            amostras[k].append(funcao(y[idx], np.asarray(p)[idx], w[idx]))
    linhas = [{"item": k, "estimativa": est[k], "ic95_inf": np.percentile(v, 2.5),
               "ic95_sup": np.percentile(v, 97.5)} for k, v in amostras.items()]
    for a, b in contrastes:
        d = np.array(amostras[a]) - np.array(amostras[b])
        linhas.append({"item": f"{a} − {b}", "estimativa": est[a] - est[b],
                       "ic95_inf": np.percentile(d, 2.5), "ic95_sup": np.percentile(d, 97.5)})
    return pd.DataFrame(linhas)


def resumir_sementes(res: pd.DataFrame, por, metrica="val_auc"):
    g = res.groupby(por)[metrica]
    return g.agg(media="mean", dp="std", minimo="min", maximo="max", n_sementes="count").reset_index()


def contraste_pareado(res: pd.DataFrame, filtro_a: dict, filtro_b: dict, metrica="val_auc"):
    """Diferença por semente (a − b): média, DP e em quantas sementes a > b.
    Com 5 sementes o menor p bilateral exato de Wilcoxon é 0,0625: reporte efeito e consistência."""
    def sel(f):
        s = res
        for k, v in f.items():
            s = s[s[k] == v]
        return s.set_index("semente")[metrica]
    a, b = sel(filtro_a), sel(filtro_b)
    d = (a - b).dropna()
    return {"diferenca_media": d.mean(), "dp": d.std(), "sementes_a_maior": int((d > 0).sum()),
            "n_sementes": int(len(d))}


# ---------------------------------------------------------------------------
# 9. Base sintética (para testar o pipeline antes da base real)
# ---------------------------------------------------------------------------
def gerar_bases_sinteticas_por_ano(pasta, anos=(2023, 2024, 2025), n_por_ano=(80_000, 220_000, 100_000),
                                   semente=7):
    """Um CSV sintético por ano (imita DENGBR23/24/25). Retorna a tupla de caminhos."""
    caminhos = []
    for i, (ano, n) in enumerate(zip(anos, n_por_ano)):
        c = Path(pasta) / f"DENGBR{str(ano)[-2:]}_sintetico.csv"
        if not c.exists():
            gerar_base_sintetica(c, n=n, semente=semente + i, ano=ano)
        caminhos.append(str(c))
    return tuple(caminhos)


def gerar_base_sintetica(caminho, n=300_000, semente=7, ano=2024):
    """CSV ';' latin1 imitando o SINAN: idade codificada (4xxx), PETÉQUIA_N/ÁCIDO_PEPT com
    acento, sinais de alarme, colunas proibidas (GRAV_*, DT_OBITO) e ausência maior em óbitos.
    NÃO contém dados reais."""
    rng = np.random.default_rng(semente)
    idade = np.clip(rng.gamma(2.2, 16, n), 0, 105)
    dias = np.clip(rng.normal(100, 45, n), 0, 364).astype(int)
    sin_pri = pd.Timestamp(f"{ano}-01-01") + pd.to_timedelta(dias, "D")
    sexo = rng.choice(["M", "F", "I"], n, p=[0.46, 0.53, 0.01])
    dados = {"ID_MUNICIP": rng.integers(110000, 530000, n).astype(str),
             "DT_NOTIFIC": (sin_pri + pd.to_timedelta(rng.integers(0, 6, n), "D")).strftime("%Y-%m-%d"),
             "DT_SIN_PRI": sin_pri.strftime("%Y-%m-%d"),
             "NU_IDADE_N": (4000 + idade.astype(int)).astype(str), "CS_SEXO": sexo}
    gest = np.where((sexo == "F") & (idade > 15) & (idade < 45), rng.choice([1, 2, 3, 5], n, p=[.03, .03, .03, .91]), 6)
    dados["CS_GESTANT"] = gest.astype(str)
    # ausências como na base real: idade, sexo e gestação às vezes em branco
    for col, frac in [("NU_IDADE_N", 0.03), ("CS_SEXO", 0.01), ("CS_GESTANT", 0.05)]:
        v = np.asarray(dados[col], dtype=object).copy()
        v[rng.random(n) < frac] = None
        dados[col] = v
    logit = -6.1 + 0.045 * (idade - 35)
    b = {}
    for c, prev, coef in [("FEBRE", .85, 0), ("MIALGIA", .75, 0), ("CEFALEIA", .75, -.2), ("EXANTEMA", .2, -.3),
                          ("VOMITO", .25, .5), ("NAUSEA", .35, .2), ("DOR_COSTAS", .25, 0), ("CONJUNTVIT", .05, 0),
                          ("ARTRITE", .08, 0), ("ARTRALGIA", .2, 0), ("PETÉQUIA_N", .08, .6), ("LEUCOPENIA", .1, .4),
                          ("LACO", .05, .3), ("DOR_RETRO", .3, -.2), ("DIABETES", .07, .7), ("HEMATOLOG", .01, .9),
                          ("HEPATOPAT", .01, 1.0), ("RENAL", .015, 1.2), ("HIPERTENSA", .15, .4),
                          ("ÁCIDO_PEPT", .02, .1), ("AUTO_IMUNE", .01, .5)]:
        b[c] = rng.random(n) < prev
        logit = logit + coef * b[c]
    gravidade_latente = rng.normal(0, 1, n) + 0.02 * (idade - 35) / 10
    logit = logit + 1.3 * gravidade_latente
    for c in ALARME:
        b[c] = rng.random(n) < 1 / (1 + np.exp(-(-3.2 + 1.1 * gravidade_latente)))
    obito = rng.random(n) < 1 / (1 + np.exp(-logit))
    for c, v in b.items():
        p_aus = np.where(obito, 0.25, 0.08) if not c.startswith("ALRM") else np.where(obito, 0.30, 0.15)
        cod = np.where(v, "1", "2").astype(object)
        cod[rng.random(n) < p_aus] = None
        cod[rng.random(n) < 0.01] = "9"
        dados[c] = cod
    cla = np.where(obito, rng.choice([11, 12], n, p=[.3, .7]), rng.choice([10, 11, 12], n, p=[.9, .08, .02]))
    cla = np.where(rng.random(n) < 0.3, 5, cla)
    # Regra do dicionário (campo 68): ALRM_* desabilitados se CLASSI_FIN não for 11 ou 12
    for c in ALARME:
        dados[c] = np.where(np.isin(cla, [11, 12]), dados[c], None)
    evo = np.where(obito, rng.choice(["2", "4"], n, p=[.85, .15]),
                   rng.choice(["1", "9", "3", None], n, p=[.85, .05, .005, .095]))
    dados["CLASSI_FIN"] = cla.astype(str)
    dados["EVOLUCAO"] = evo
    dados["DT_OBITO"] = np.where(obito, dados["DT_NOTIFIC"], None)
    dados["GRAV_PULSO"] = np.where(obito, "1", "2")
    df = pd.DataFrame(dados)
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(caminho, sep=";", index=False, encoding="latin1")
    return caminho
