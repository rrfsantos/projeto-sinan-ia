"""Testes automatizados. Rodar com:  pytest -q tests/
Marcadores (como no projeto da LTH, cada notebook roda o seu grupo):
  dados      -> notebook 01
  modelos    -> notebooks 02–04
  avaliacao  -> notebook 05
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sinan_ia as s  # noqa: E402


# --------------------------------------------------------------------------- fixtures
@pytest.fixture(scope="module")
def ambiente(tmp_path_factory):
    raiz = tmp_path_factory.mktemp("sinan")
    base = s.gerar_base_sintetica(raiz / "base.csv", n=60_000, semente=3)
    cfg = s.Config(caminho_arquivo=str(base), pasta_resultados=str(raiz / "res"),
                   max_curas_avaliacao=20_000, orcamento_busca=2, sementes_modelo=(0, 1))
    pq, _ = s.converter_para_parquet(cfg, pasta_cache=raiz / "cache")
    coorte, fluxo, fmt, vazias = s.construir_coorte(pq, cfg)
    part, cortes = s.particionar_temporal(coorte, cfg)
    amostras, resumo, treino_razoes = s.amostrar_particoes(coorte, part, cfg)
    reg = s.Registro(cfg)
    reg.salvar_artefato("amostras", amostras)
    reg.salvar_artefato("treino_razoes", treino_razoes)
    reg.salvar_metadados("prevalencias_razao", s.prevalencias_por_razao(treino_razoes, cfg.razoes_sensibilidade))
    tr = resumo.set_index("particao").loc["treino"]
    reg.salvar_metadados("prevalencias", {
        "treino_populacao": tr.obitos_populacao / (tr.obitos_populacao + tr.curas_populacao),
        "treino_amostra": tr.obitos_amostra / (tr.obitos_amostra + tr.curas_amostra)})
    return dict(raiz=raiz, cfg=cfg, pq=pq, coorte=coorte, fluxo=fluxo, part=part, cortes=cortes,
                amostras=amostras, resumo=resumo, reg=reg, vazias=vazias, treino_razoes=treino_razoes)


# --------------------------------------------------------------------------- dados
@pytest.mark.dados
@pytest.mark.parametrize("entrada,esperado", [("PETÉQUIA_N", "PETEQUIA_N"), (" ácido_pept ", "ACIDO_PEPT"),
                                              ("evolucao", "EVOLUCAO"), ("DOR_RETRO", "DOR_RETRO")])
def test_normalizar_nome(entrada, esperado):
    assert s.normalizar_nome(entrada) == esperado


@pytest.mark.dados
def test_mapear_colunas_detecta_duplicatas():
    with pytest.raises(ValueError):
        s.mapear_colunas(["ACIDO_PEPT", "ÁCIDO_PEPT"])
    assert s.mapear_colunas(["PETÉQUIA_N"]) == {"PETEQUIA_N": "PETÉQUIA_N"}


@pytest.mark.dados
def test_codificar_sim_nao():
    r = s.codificar_sim_nao(pd.Series(["1", "1.0", " 2 ", "9", "", None, "x", "1,0"]))
    esperado = [1, 1, 0, np.nan, np.nan, np.nan, np.nan, 1]
    np.testing.assert_array_equal(r.to_numpy(), np.array(esperado, dtype="float32"))


@pytest.mark.dados
def test_idade_sinan():
    r = s.decodificar_idade(pd.Series(["4025", "3006", "2010", "1012", "4150", "5000", None]), "sinan")
    np.testing.assert_allclose(r.iloc[:4].to_numpy(), [25, 0.5, 10 / 365.25, 12 / (24 * 365.25)], rtol=1e-5)
    assert r.iloc[4:].isna().all()


@pytest.mark.dados
def test_detectar_formato_idade():
    assert s.detectar_formato_idade(pd.Series(["4025", "4030", "3002"])) == "sinan"
    assert s.detectar_formato_idade(pd.Series(["25", "30", "2"])) == "anos"


@pytest.mark.dados
def test_sexo_gestante():
    np.testing.assert_array_equal(s.codificar_sexo(pd.Series(["M", "f", "I", None])).to_numpy(),
                                  np.array([1, 0, np.nan, np.nan], "float32"))
    np.testing.assert_array_equal(s.codificar_gestante(pd.Series(["1", "4", "5", "6", "9"])).to_numpy(),
                                  np.array([1, 1, 0, 0, np.nan], "float32"))


@pytest.mark.dados
@pytest.mark.parametrize("valor", ["2024-03-05", "20240305", "05/03/2024"])
def test_datas(valor):
    assert s.codificar_data(pd.Series([valor])).iloc[0] == pd.Timestamp("2024-03-05")


@pytest.mark.dados
def test_datas_implausiveis_viram_nat():
    assert s.codificar_data(pd.Series(["1900-01-01", "2999-01-01"])).isna().all()


@pytest.mark.dados
def test_nenhum_atributo_proibido():
    for nome, cols in s.CONJUNTOS.items():
        assert not set(cols) & s.PROIBIDAS, nome
        assert not any(c.startswith(("GRAV_", "DT_")) for c in cols), nome


@pytest.mark.dados
def test_conjuntos_aninhados():
    b0, b1, b2 = (set(s.CONJUNTOS[k]) for k in ["B0_demografia", "B1_atendimento", "B2_retrospectivo"])
    assert b0 < b1 < b2 and b2 - b1 == set(s.ALARME)


@pytest.mark.dados
def test_coorte_rotulos_e_classes(ambiente):
    c = ambiente["coorte"]
    assert set(c.obito.unique()) <= {0, 1}
    assert set(c.classi_fin.unique()) <= {10, 11, 12}
    f = ambiente["fluxo"]
    assert f["incluidos"] == f["obitos_incluidos"] + f["curas_incluidas"] == len(c)
    assert not ambiente["vazias"], "PETEQUIA_N/ACIDO_PEPT com acento devem ser lidas"


@pytest.mark.dados
def test_colunas_proibidas_nao_entram_no_parquet(ambiente):
    import pyarrow.parquet as pq
    nomes = set(pq.ParquetFile(ambiente["pq"]).schema_arrow.names)
    assert "DT_OBITO" not in nomes and "GRAV_PULSO" not in nomes and "ID_MUNICIP" not in nomes


@pytest.mark.dados
def test_evolucao4_como_obito_aumenta_obitos(ambiente):
    from dataclasses import replace
    cfg4 = replace(ambiente["cfg"], evolucao4_como_obito=True)
    _, f4, _, _ = s.construir_coorte(ambiente["pq"], cfg4)
    assert f4["obitos_incluidos"] > ambiente["fluxo"]["obitos_incluidos"]


@pytest.mark.dados
def test_particao_temporal_sem_sobreposicao(ambiente):
    c, p = ambiente["coorte"], ambiente["part"]
    assert c.data_ref[p == "treino"].max() < c.data_ref[p == "validacao"].min()
    assert c.data_ref[p == "validacao"].max() < c.data_ref[p == "teste"].min()


@pytest.mark.dados
def test_amostragem_preserva_obitos_e_pesos(ambiente):
    a, c, p = ambiente["amostras"], ambiente["coorte"], ambiente["part"]
    for nome in ["treino", "validacao", "teste"]:
        sub, pop = a[a.particao == nome], c[p == nome]
        assert sub.obito.sum() == pop.obito.sum()  # todos os óbitos ficam
        # pesos reconstroem a população de cada classe
        assert np.isclose(sub.loc[sub.obito == 0, "peso"].sum(), (pop.obito == 0).sum())
        assert sub.id_linha.is_unique
    assert not set(a[a.particao == "treino"].id_linha) & set(a[a.particao == "teste"].id_linha)


@pytest.mark.dados
def test_razao_treino(ambiente):
    t = ambiente["amostras"].query("particao == 'treino'")
    assert (t.obito == 0).sum() == min(10 * t.obito.sum(), (t.obito == 0).sum())


# --------------------------------------------------------------------------- registro
@pytest.mark.dados
def test_registro_id_depende_da_config(ambiente):
    from dataclasses import replace
    cfg = ambiente["cfg"]
    assert s.Registro(cfg).exp_id == ambiente["reg"].exp_id
    assert s.Registro(replace(cfg, semente_amostragem=99)).exp_id != ambiente["reg"].exp_id


@pytest.mark.dados
def test_registro_recusa_config_adulterada(ambiente, tmp_path):
    from dataclasses import replace
    cfg = replace(ambiente["cfg"], pasta_resultados=str(tmp_path))
    reg = s.Registro(cfg)
    arq = reg.pasta / "config.json"
    d = json.loads(arq.read_text())
    d["payload"]["config"]["orcamento_busca"] = 999
    arq.write_text(json.dumps(d))
    with pytest.raises(RuntimeError):
        s.Registro(cfg)


@pytest.mark.dados
def test_artefato_adulterado_e_recusado(ambiente, tmp_path):
    from dataclasses import replace
    reg = s.Registro(replace(ambiente["cfg"], pasta_resultados=str(tmp_path)))
    reg.salvar_artefato("x", pd.DataFrame({"a": [1, 2]}))
    pd.DataFrame({"a": [1, 3]}).to_parquet(reg.pasta / "x.parquet", index=False)
    with pytest.raises(RuntimeError):
        reg.carregar_artefato("x")


@pytest.mark.dados
def test_teste_bloqueado_ate_congelar(ambiente, tmp_path):
    from dataclasses import replace
    reg = s.Registro(replace(ambiente["cfg"], pasta_resultados=str(tmp_path)))
    reg.salvar_artefato("amostras", ambiente["amostras"])
    with pytest.raises(PermissionError):
        s.carregar_particao(reg, "teste")
    with pytest.raises(RuntimeError):
        s.carregar_particao(reg, "teste", liberar_teste=True)
    reg.congelar_selecao({"modelo": "logistica"})
    assert len(s.carregar_particao(reg, "teste", liberar_teste=True)) > 0
    with pytest.raises(RuntimeError):
        reg.congelar_selecao({"modelo": "outro"})


# --------------------------------------------------------------------------- modelos
@pytest.mark.modelos
def test_correcao_prevalencia():
    p = np.array([0.1, 0.5, 0.9])
    np.testing.assert_allclose(s.corrigir_prevalencia(p, 0.2, 0.2), p, rtol=1e-9)
    q = s.corrigir_prevalencia(p, 0.5, 0.01)
    assert np.all(np.diff(q) > 0) and np.all(q < p)
    # odds multiplicadas exatamente por (pi/(1-pi)) / (pis/(1-pis))
    np.testing.assert_allclose(q / (1 - q), p / (1 - p) * (0.01 / 0.99), rtol=1e-9)


@pytest.mark.modelos
def test_correcao_recupera_calibracao():
    rng = np.random.default_rng(0)
    n = 400_000
    x = rng.normal(size=n)
    y = rng.random(n) < 1 / (1 + np.exp(-(-5 + 1.5 * x)))
    from sklearn.linear_model import LogisticRegression
    pos, neg = np.flatnonzero(y), np.flatnonzero(~y)
    neg_s = rng.choice(neg, 10 * len(pos), replace=False)
    idx = np.concatenate([pos, neg_s])
    m = LogisticRegression().fit(x[idx, None], y[idx])
    p = s.corrigir_prevalencia(m.predict_proba(x[:, None])[:, 1], len(pos) / len(idx), y.mean())
    assert abs(p.mean() - y.mean()) / y.mean() < 0.05


@pytest.mark.modelos
def test_metricas_ponderadas_igual_sklearn_com_peso_1():
    from sklearn.metrics import roc_auc_score
    rng = np.random.default_rng(1)
    y, p = rng.integers(0, 2, 500), rng.random(500)
    m = s.metricas(y, p, np.ones(500))
    assert np.isclose(m["auc"], roc_auc_score(y, p))


@pytest.mark.modelos
def test_vpp_ponderado_estima_populacao():
    rng = np.random.default_rng(2)
    n = 200_000
    y = (rng.random(n) < 0.01).astype(int)
    p = np.clip(0.3 * y + rng.random(n) * 0.7, 0, 1)
    real = s.metricas_limiar(y, p, np.ones(n), 0.6)["vpp"]
    neg = np.flatnonzero(y == 0)
    neg_s = rng.choice(neg, 20_000, replace=False)
    idx = np.concatenate([np.flatnonzero(y), neg_s])
    w = np.where(y[idx] == 1, 1.0, len(neg) / len(neg_s))
    estimado = s.metricas_limiar(y[idx], p[idx], w, 0.6)["vpp"]
    assert abs(estimado - real) / real < 0.1


@pytest.mark.modelos
def test_limiar_sensibilidade():
    y = np.array([1, 1, 1, 1, 1, 0, 0])
    p = np.array([.9, .8, .7, .6, .5, .4, .3])
    lim = s.limiar_para_sensibilidade(y, p, 0.8)
    assert lim == 0.6 and s.metricas_limiar(y, p, np.ones(7), lim)["sensibilidade"] == 0.8


@pytest.mark.modelos
@pytest.mark.parametrize("modelo", s.MODELOS)
@pytest.mark.parametrize("repr_", s.REPRESENTACOES)
def test_todos_modelos_treinam(ambiente, modelo, repr_):
    tr = s.carregar_particao(ambiente["reg"], "treino")
    tr = tr.sample(min(3000, len(tr)), random_state=0)
    cols = s.atributos_disponiveis("B1_atendimento", ambiente["vazias"])
    est = s.construir_modelo(modelo, next(iter(__import__("sklearn.model_selection", fromlist=["x"])
                                               .ParameterSampler(s.espacos_busca()[modelo], 1, random_state=0))),
                             cols, repr_, 0)
    est.fit(tr[cols], tr.obito)
    p = est.predict_proba(tr[cols])[:, 1]
    assert p.shape == (len(tr),) and np.all((p >= 0) & (p <= 1))


@pytest.mark.modelos
def test_executar_condicao_cache_e_sinal(ambiente):
    reg = ambiente["reg"]
    tr, va = s.carregar_particao(reg, "treino"), s.carregar_particao(reg, "validacao")
    cols = s.atributos_disponiveis("B2_retrospectivo", ambiente["vazias"])
    l1 = s.executar_condicao(reg, "T", "logistica", "B2_retrospectivo", "indicadores", 0, tr, va, cols)
    l2 = s.executar_condicao(reg, "T", "logistica", "B2_retrospectivo", "indicadores", 0, tr, va, cols)
    assert l1["chave"] == l2["chave"] and (reg.resultados().chave == l1["chave"]).sum() == 1
    assert l1["val_auc"] > 0.7, "base sintética tem sinal forte"
    perm = s.executar_condicao(reg, "T", "logistica", "B2_retrospectivo", "indicadores", 0, tr, va, cols,
                               embaralhar_rotulos=True)
    # Com rótulos embaralhados a AUC de validação NÃO fica exatamente em 0,5: escolher a melhor
    # configuração pela validação infla a métrica (por isso o teste é reservado). Exigimos só
    # que o controle fique bem abaixo do modelo real.
    assert perm["val_auc"] < l1["val_auc"] - 0.1


# --------------------------------------------------------------------------- avaliação
@pytest.mark.avaliacao
def test_bootstrap_pareado():
    rng = np.random.default_rng(4)
    y = rng.integers(0, 2, 2000)
    bom, ruim = y + rng.normal(0, .5, 2000), rng.random(2000)
    from sklearn.metrics import roc_auc_score
    r = s.bootstrap(y, np.ones(2000), {"bom": bom, "ruim": ruim},
                    lambda y, p, w: roc_auc_score(y, p, sample_weight=w), [("bom", "ruim")], B=200)
    d = r.set_index("item").loc["bom − ruim"]
    assert d.ic95_inf > 0 and r.set_index("item").loc["bom"].ic95_inf < r.set_index("item").loc["bom"].estimativa


@pytest.mark.avaliacao
def test_contraste_pareado():
    res = pd.DataFrame({"semente": [0, 1, 2, 0, 1, 2], "m": ["a"] * 3 + ["b"] * 3,
                        "val_auc": [.8, .81, .79, .78, .8, .8]})
    c = s.contraste_pareado(res, {"m": "a"}, {"m": "b"})
    assert c["n_sementes"] == 3 and c["sementes_a_maior"] == 2


@pytest.mark.avaliacao
def test_ece_perfeito_e_ruim():
    rng = np.random.default_rng(5)
    p = rng.random(100_000)
    y = (rng.random(100_000) < p).astype(int)
    w = np.ones_like(p)
    assert s.ece_ponderado(y, p, w) < 0.01
    assert s.ece_ponderado(y, np.clip(p + 0.3, 0, 1), w) > 0.2


# --------------------------------------------------------------------------- vários anos / corte único
@pytest.fixture(scope="module")
def ambiente_anos(tmp_path_factory):
    raiz = tmp_path_factory.mktemp("anos")
    arquivos = s.gerar_bases_sinteticas_por_ano(raiz, n_por_ano=(15_000, 40_000, 20_000))
    cfg = s.Config(caminho_arquivo=arquivos, cortes_temporais=("2025-01-01",),
                   pasta_resultados=str(raiz / "res"), max_curas_avaliacao=20_000)
    pq, cols = s.converter_para_parquet(cfg, pasta_cache=raiz / "cache")
    coorte, fluxo, _, _ = s.construir_coorte(pq, cfg)
    part, cortes = s.particionar_temporal(coorte, cfg)
    return dict(arquivos=arquivos, cfg=cfg, pq=pq, cols=cols, coorte=coorte, part=part, cortes=cortes)


@pytest.mark.dados
def test_varios_arquivos_concatenados(ambiente_anos):
    import pyarrow.parquet as pq
    meta = json.loads((Path(ambiente_anos["pq"]).parent / "base.json").read_text())
    assert meta["linhas"] == 75_000 and len(meta["linhas_por_arquivo"]) == 3
    assert "ARQUIVO" in ambiente_anos["cols"]
    aud = s.auditar_por_arquivo(ambiente_anos["pq"])
    assert len(aud) == 3


@pytest.mark.dados
def test_impressao_muda_se_um_ano_muda(ambiente_anos, tmp_path):
    from dataclasses import replace
    cfg = ambiente_anos["cfg"]
    so_dois = replace(cfg, caminho_arquivo=ambiente_anos["arquivos"][:2])
    assert s.impressao_dados(so_dois) != s.impressao_dados(cfg)
    invertido = replace(cfg, caminho_arquivo=tuple(reversed(ambiente_anos["arquivos"])))
    assert s.impressao_dados(invertido) == s.impressao_dados(cfg)


@pytest.mark.dados
def test_corte_unico_treino_antes_e_2025_sorteado(ambiente_anos):
    c, p = ambiente_anos["coorte"], ambiente_anos["part"]
    corte, corte2 = ambiente_anos["cortes"]
    assert corte2 is None and corte == pd.Timestamp("2025-01-01")
    assert c.data_ref[p == "treino"].max() < corte
    assert c.data_ref[p == "treino"].dt.year.isin([2023, 2024]).all()
    assert c.data_ref[p != "treino"].min() >= corte
    for classe in (0, 1):
        nv = ((p == "validacao") & (c.obito == classe)).sum()
        nt = ((p == "teste") & (c.obito == classe)).sum()
        assert abs(nv - nt) <= 1, "sorteio estratificado 50/50 por classe"


@pytest.mark.dados
def test_corte_unico_reprodutivel(ambiente_anos):
    p2, _ = s.particionar_temporal(ambiente_anos["coorte"], ambiente_anos["cfg"])
    assert (p2 == ambiente_anos["part"]).all()


@pytest.mark.dados
def test_cortes_invalidos():
    with pytest.raises(ValueError):
        s.Config(caminho_arquivo="x.csv", cortes_temporais=("2025-01-01", "2024-01-01"))
    with pytest.raises(ValueError):
        s.Config(caminho_arquivo="x.csv", cortes_temporais=("2023-01-01", "2024-01-01", "2025-01-01"))


# --------------------------------------------------------------------------- download e .csv.zip
@pytest.fixture(scope="module")
def servidor_local(tmp_path_factory):
    """Imita o S3 do Ministério com URLs file:// (sem rede)."""
    import zipfile
    raiz = tmp_path_factory.mktemp("s3")
    for i, ano in enumerate((2023, 2024)):
        csv_ = s.gerar_base_sintetica(raiz / f"DENGBR{str(ano)[-2:]}.csv", n=5_000, semente=20 + i, ano=ano)
        with zipfile.ZipFile(raiz / f"DENGBR{str(ano)[-2:]}.csv.zip", "w", zipfile.ZIP_DEFLATED) as z:
            z.write(csv_, arcname=Path(csv_).name)
    return raiz


@pytest.mark.dados
def test_download_e_cache(servidor_local, tmp_path):
    url = servidor_local.as_uri() + "/DENGBR{aa}.csv.zip"
    caminhos = s.baixar_sinan_dengue((2023, 2024), pasta=tmp_path, url_modelo=url)
    assert [Path(c).name for c in caminhos] == ["DENGBR23.csv.zip", "DENGBR24.csv.zip"]
    log = json.loads((tmp_path / "downloads.json").read_text())
    assert set(log) == {"DENGBR23.csv.zip", "DENGBR24.csv.zip"} and log["DENGBR23.csv.zip"]["sha256"]
    mtime = Path(caminhos[0]).stat().st_mtime
    s.baixar_sinan_dengue((2023,), pasta=tmp_path, url_modelo=url)  # já existe: não baixa
    assert Path(caminhos[0]).stat().st_mtime == mtime
    assert not list(tmp_path.glob("*.part"))


@pytest.mark.dados
def test_download_falho_nao_deixa_arquivo(tmp_path):
    with pytest.raises(RuntimeError):
        s.baixar_sinan_dengue((2099,), pasta=tmp_path, url_modelo=tmp_path.as_uri() + "/nao_existe{aa}.zip",
                              tentativas=1)
    assert not list(tmp_path.glob("*.zip*"))


@pytest.mark.dados
def test_zip_lido_direto(servidor_local, tmp_path):
    cfg = s.Config(caminho_arquivo=(str(servidor_local / "DENGBR23.csv.zip"),
                                    str(servidor_local / "DENGBR24.csv.zip")),
                   cortes_temporais=("2024-01-01",), pasta_resultados=str(tmp_path / "r"))
    pq, cols = s.converter_para_parquet(cfg, pasta_cache=tmp_path / "c")
    coorte, fluxo, _, vazias = s.construir_coorte(pq, cfg)
    assert fluxo["total"] == 10_000 and not vazias and "PETEQUIA_N" in cols


@pytest.mark.dados
def test_csv_utf8_detectado(tmp_path):
    origem = s.gerar_base_sintetica(tmp_path / "a.csv", n=2_000)
    df = pd.read_csv(origem, sep=";", encoding="latin1", dtype=str)
    utf = tmp_path / "utf8.csv"
    df.to_csv(utf, sep=",", index=False, encoding="utf-8")
    assert s._codificacao_csv(utf) == "utf-8" and s._codificacao_csv(origem) == "latin1"
    assert "PETEQUIA_N" in s._colunas_arquivo(utf) and "ACIDO_PEPT" in s._colunas_arquivo(utf)


# --------------------------------------------------------------------------- razões de amostragem (H3b)
@pytest.mark.dados
def test_razoes_aninhadas_e_iguais_ao_treino_principal(ambiente):
    tr = ambiente["treino_razoes"]
    a1, a10, a50 = (s.selecionar_razao(tr, r) for r in (1, 10, 50))
    ids = [set(a.id_linha) for a in (a1, a10, a50)]
    assert ids[0] < ids[1] < ids[2], "amostras devem ser aninhadas"
    for a, r in [(a1, 1), (a10, 10)]:
        assert (a.obito == 0).sum() == r * a.obito.sum()
    principal = ambiente["amostras"].query("particao == 'treino'")
    assert set(principal.id_linha) == ids[1], "1:10 deve ser exatamente o treino principal"
    assert set(a50.id_linha) <= set(ambiente["coorte"][ambiente["part"] == "treino"].id_linha)


@pytest.mark.dados
def test_prevalencias_por_razao(ambiente):
    prev = s.prevalencias_por_razao(ambiente["treino_razoes"], (1, 10))
    assert np.isclose(prev["1"], 0.5) and np.isclose(prev["10"], 1 / 11)


@pytest.mark.dados
def test_config_exige_razao_principal_nas_sensibilidades():
    with pytest.raises(ValueError):
        s.Config(caminho_arquivo="x.csv", razoes_sensibilidade=(1, 50))


@pytest.mark.modelos
def test_chave_razao_nao_muda_chaves_antigas():
    assert s.chave_condicao("principal", "logistica", "B1", "indicadores", 0) == \
        "principal__logistica__B1__indicadores__s0"
    assert s.chave_condicao("razao", "logistica", "B1", "indicadores", 0, razao=50).endswith("__r50__s0")


@pytest.mark.modelos
def test_params_json_ida_e_volta():
    p = {"hidden_layer_sizes": (64, 32), "alpha": 1e-4, "learning_rate_init": 1e-3}
    assert s.params_de_json(s._params_json(p)) == p


@pytest.mark.modelos
def test_execucao_com_params_fixos_e_razao(ambiente):
    reg = ambiente["reg"]
    va = s.carregar_particao(reg, "validacao")
    cols = s.atributos_disponiveis("B1_atendimento", ambiente["vazias"])
    base = s.executar_condicao(reg, "principal", "logistica", "B1_atendimento", "indicadores", 0,
                               s.carregar_particao(reg, "treino"), va, cols)
    params = s.params_de_json(base["params"])
    tr1 = s.selecionar_razao(ambiente["treino_razoes"], 1)
    l = s.executar_condicao(reg, "razao", "logistica", "B1_atendimento", "indicadores", 0, tr1, va, cols,
                            razao=1, params_fixos=params)
    assert l["razao_treino"] == 1 and l["orcamento_configs"] == 1 and not l["busca"]
    assert l["linhas_treino"] == 2 * tr1.obito.sum()
    # depois da correção de prevalência, o risco médio deve ficar perto do observado nas duas razões
    for linha in (base, l):
        assert abs(linha["val_risco_medio_previsto_%"] - linha["val_prevalencia_observada_%"]) < \
            0.5 * linha["val_prevalencia_observada_%"]
    assert l["val_ece_bruta"] > l["val_ece"], "1:1 sem correção deve estar bem mais descalibrado"


# --------------------------------------------------------------------------- auditoria pós-relatório
@pytest.mark.modelos
def test_calibracao_logistica():
    rng = np.random.default_rng(11)
    n = 300_000
    lp = rng.normal(-5, 1.5, n)
    p = 1 / (1 + np.exp(-lp))
    y = (rng.random(n) < p).astype(int)
    w = np.ones(n)
    citl, incl = s.calibracao_logistica(y, p, w)
    assert abs(citl) < 0.05 and abs(incl - 1) < 0.05
    p_extremo = 1 / (1 + np.exp(-(2 * lp + 5)))          # previsões extremas demais -> inclinação < 1
    assert s.calibracao_logistica(y, p_extremo, w)[1] < 0.6
    p_baixo = 1 / (1 + np.exp(-(lp - 1)))                  # subestima -> CITL > 0
    assert abs(s.calibracao_logistica(y, p_baixo, w)[0] - 1) < 0.05


@pytest.mark.modelos
def test_metricas_trazem_calibracao():
    rng = np.random.default_rng(1)
    y, p = rng.integers(0, 2, 2000), rng.random(2000)
    m = s.metricas(y, p, np.ones(2000))
    assert {"calib_in_the_large", "inclinacao_calibracao"} <= set(m)


@pytest.mark.dados
def test_ausencia_alarme_por_classificacao(ambiente):
    tab = s.ausencia_por_classificacao(ambiente["pq"], ambiente["cfg"]).set_index("campo")
    alrm = tab.loc[s.ALARME]
    assert (alrm["ausente_%_classe_10"] == 100).all(), "regra do dicionário: ALRM_* vazios se CLASSI_FIN=10"
    assert (alrm["ausente_%_classe_12"] < 60).all()
    sint = tab.loc[s.SINTOMAS]
    assert (sint["ausente_%_classe_10"] < 60).all(), "sintomas são obrigatórios em todas as classes"


@pytest.mark.dados
def test_b2_vaza_classificacao_na_coorte(ambiente):
    c = ambiente["coorte"]
    assert c.loc[c.classi_fin == 10, s.ALARME].isna().all().all()


@pytest.mark.dados
def test_incluidos_excluidos(ambiente):
    comp = s.comparar_incluidos_excluidos(ambiente["pq"], ambiente["cfg"], "sinan")
    assert "incluido (evolucao 1/2)" in set(comp.grupo) and comp.n.sum() > ambiente["fluxo"]["incluidos"]
    assert {"idade_media", "masculino_%", "sintomas_ausentes_%"} <= set(comp.columns)
    inc = comp.set_index("grupo").loc["incluido (evolucao 1/2)", "n"]
    assert inc == ambiente["fluxo"]["incluidos"] + ambiente["fluxo"]["sem_data"]


@pytest.mark.avaliacao
def test_metricas_subgrupos(ambiente):
    te = ambiente["amostras"].query("particao == 'teste'")
    p = np.clip(te.obito * 0.3 + np.random.default_rng(0).random(len(te)) * 0.5, 0, 1)
    sub = s.metricas_subgrupos(te, p, B=20)
    assert set(sub.variavel) == {"sexo", "faixa_etaria", "trimestre"}
    assert (sub.dropna(subset=["auc"]).auc > 0.5).all()


@pytest.mark.dados
def test_versoes_registradas(ambiente):
    cfg_json = json.loads((ambiente["reg"].pasta / "config.json").read_text())
    assert cfg_json["ambiente"]["scikit-learn"] and cfg_json["ambiente"]["python"]


@pytest.mark.avaliacao
def test_metricas_subgrupos_com_idade_e_sexo_ausentes(ambiente):
    te = ambiente["amostras"].query("particao == 'teste'").copy()
    te.loc[te.index[::7], "idade_anos"] = np.nan        # como na base real
    te.loc[te.index[::5], "sexo_masc"] = np.nan
    p = np.clip(te.obito * 0.3 + np.random.default_rng(0).random(len(te)) * 0.5, 0, 1)
    sub = s.metricas_subgrupos(te, p, B=10)
    n_sexo = sub.query("variavel == 'sexo'")
    assert set(n_sexo.subgrupo) == {"masculino", "feminino"}
    assert n_sexo.obitos.sum() == te.loc[te.sexo_masc.notna(), "obito"].sum()


@pytest.mark.modelos
def test_calibracao_separacao_perfeita_nao_explode():
    y = np.array([0] * 500 + [1] * 50)
    p = np.where(y == 1, 0.999999, 1e-7)
    citl, incl = s.calibracao_logistica(y, p, np.ones(len(y)))
    assert (np.isnan(incl) or abs(incl) < 50) and (np.isnan(citl) or abs(citl) < 50)


@pytest.mark.dados
def test_base_sintetica_tem_idade_e_sexo_ausentes(ambiente):
    c = ambiente["coorte"]
    assert 0 < c.idade_anos.isna().mean() < 0.1 and 0 < c.sexo_masc.isna().mean() < 0.1


# --------------------------------------------------------------------------- integridade do código
@pytest.mark.dados
def test_nucleo_igual_em_todas_as_versoes_publicadas():
    atual = s.assinatura_codigo()
    for sha, v in s.VERSOES_CONHECIDAS.items():
        assert v["nucleo"] == atual["nucleo"], f"núcleo mudou desde o commit {v['commit']}"


@pytest.mark.dados
def test_registro_grava_assinaturas_e_historico(ambiente):
    reg = ambiente["reg"]
    cfg_json = json.loads((reg.pasta / "config.json").read_text())
    assert cfg_json["assinaturas"] == s.assinatura_codigo()
    s.Registro(ambiente["cfg"])
    linhas = (reg.pasta / "historico_codigo.jsonl").read_text().strip().splitlines()
    assert len(linhas) >= 2 and json.loads(linhas[-1])["nucleo"] == s.assinatura_codigo()["nucleo"]


@pytest.mark.dados
def test_registro_recusa_nucleo_diferente(ambiente, tmp_path):
    from dataclasses import replace
    cfg = replace(ambiente["cfg"], pasta_resultados=str(tmp_path))
    reg = s.Registro(cfg)
    arq = reg.pasta / "config.json"
    d = json.loads(arq.read_text())
    d["sha256_modulo"] = "0" * 64                       # código diferente...
    d["assinaturas"]["nucleo"] = "outro_nucleo"         # ...com núcleo diferente
    arq.write_text(json.dumps(d))
    with pytest.raises(RuntimeError, match="NÚCLEO"):
        s.Registro(cfg)
    d["assinaturas"] = dict(s.assinatura_codigo(), metricas="outras")   # só métricas mudaram: só avisa
    arq.write_text(json.dumps(d))
    with pytest.warns(UserWarning, match="MÉTRICAS"):
        s.Registro(cfg)


@pytest.mark.dados
def test_experimento_antigo_verificado_pela_tabela(ambiente, tmp_path):
    from dataclasses import replace
    cfg = replace(ambiente["cfg"], pasta_resultados=str(tmp_path))
    reg = s.Registro(cfg)
    arq = reg.pasta / "config.json"
    d = json.loads(arq.read_text())
    d.pop("assinaturas"); d["sha256_modulo"] = "a98bd659136c" + "0" * 52   # como o experimento real
    arq.write_text(json.dumps(d))
    ref, origem = reg.assinaturas_registradas()
    assert ref["nucleo"] == s.assinatura_codigo()["nucleo"] and "01cf4c5" in origem


@pytest.mark.dados
def test_auditar_datas(ambiente):
    resumo, cruz = s.auditar_datas(ambiente["pq"], ambiente["cfg"])
    assert resumo.registros.sum() == ambiente["fluxo"]["incluidos"] + ambiente["fluxo"]["sem_data"]
    assert (resumo.sintomas_depois_da_notificacao == 0).all()      # sintética: notificação 0–5 dias depois
    assert resumo.dias_sintomas_ate_notificacao_mediana.between(0, 5).all()


@pytest.mark.dados
def test_proveniencia_arquivada_corresponde_as_versoes():
    raiz = Path(__file__).resolve().parents[1] / "proveniencia"
    shas = {s._sha256_arquivo(p)[:12]: p for p in raiz.glob("sinan_ia_*.py")}
    for sha, v in s.VERSOES_CONHECIDAS.items():
        assert sha in shas and v["commit"] in shas[sha].name


@pytest.mark.dados
def test_comparar_definicoes_nucleo_inalterado_desde_o_original():
    raiz = Path(__file__).resolve().parents[1]
    comp = s.comparar_definicoes(raiz / "proveniencia" / "sinan_ia_01cf4c5.py", raiz / "sinan_ia.py")
    assert comp.query("categoria == 'núcleo' and estado != 'igual'").empty
    assert set(comp.query("estado == 'alterada'").categoria) <= {"métricas", "infraestrutura"}
    assert not comp.query("definicao == 'construir_modelo'").empty


@pytest.mark.dados
def test_comparar_definicoes_detecta_mudanca_no_nucleo(tmp_path):
    raiz = Path(__file__).resolve().parents[1]
    texto = (raiz / "sinan_ia.py").read_text(encoding="utf-8")
    alterado = tmp_path / "x.py"
    alterado.write_text(texto.replace('"C": loguniform(1e-3, 10)', '"C": loguniform(1e-2, 10)'), encoding="utf-8")
    comp = s.comparar_definicoes(raiz / "sinan_ia.py", alterado)
    assert comp.query("estado != 'igual'").definicao.tolist() == ["espacos_busca"]
    assert comp.query("definicao == 'espacos_busca'").categoria.item() == "núcleo"
