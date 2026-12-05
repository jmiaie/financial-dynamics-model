<div align="center">

# Financial Dynamics Model
### Modelo de Dinamica Financeira

### Pipeline de Dinamica de Sistemas Bayesiano para Classificacao de Regimes de Mercado

[![PyPI version](https://img.shields.io/pypi/v/financial-dynamics?color=0d7377&style=flat-square)](https://pypi.org/project/financial-dynamics/)
[![Python](https://img.shields.io/pypi/pyversions/financial-dynamics?style=flat-square)](https://pypi.org/project/financial-dynamics/)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-0d7377.svg?style=flat-square)](../LICENSE)
[![Tests](https://img.shields.io/badge/tests-377%20passed-0d7377?style=flat-square)](#testes)
[![Downloads](https://img.shields.io/pypi/dm/financial-dynamics?color=0d7377&style=flat-square)](https://pypi.org/project/financial-dynamics/)
[![Coverage](https://img.shields.io/badge/coverage-95%25-0d7377?style=flat-square)](#testes)
[![mypy](https://img.shields.io/badge/type%20checked-mypy-0d7377?style=flat-square)](https://mypy-lang.org/)
[![Streamlit](https://img.shields.io/badge/demo-live-0d7377?style=flat-square&logo=streamlit)](https://financial-dynamics-model.streamlit.app)

**Transforma dados brutos OHLCV em probabilidades de regime interpretaveis para trading quantitativo e gestao de risco.**

[Demo ao Vivo](https://financial-dynamics-model.streamlit.app) &nbsp;|&nbsp; [Documentacao](#documentacao) &nbsp;|&nbsp; [Instalacao](#instalacao) &nbsp;|&nbsp; [Referencia da API](#api-python)

[English](../README.md) &nbsp;|&nbsp; [中文](README_zh.md) &nbsp;|&nbsp; [日本語](README_ja.md) &nbsp;|&nbsp; [한국어](README_ko.md) &nbsp;|&nbsp; [Español](README_es.md) &nbsp;|&nbsp; **[Portugues](README_pt.md)**

<sub>As traduções podem estar desatualizadas; o README em inglês é a referência.</sub>

---

<table>
<tr>
<td align="center"><strong>9 ativos</strong><br><sub>Validação fora da amostra</sub></td>
<td align="center"><strong>377</strong><br><sub>Testes</sub></td>
<td align="center"><strong>5</strong><br><sub>Fases do Pipeline</sub></td>
<td align="center"><strong>4</strong><br><sub>Regimes de Mercado</sub></td>
<td align="center"><strong>12</strong><br><sub>Camadas 3D</sub></td>
</tr>
</table>

</div>

---

## Status da validação

Leia antes de confiar no resultado. Método completo e tabelas: [VALIDATION.md](VALIDATION.md). Roteiro: [ROADMAP.md](ROADMAP.md).

- **Para que serve.** Testado fora da amostra em nove ativos desde 2013, o rótulo Risk-Off antecipa quedas de mais de 5% cerca de 1,7 vez mais do que o acaso, no mesmo nível de um quartil de volatilidade histórica, e muda menos de 8 vezes por ano (o quartil, 23).
- **Para que não serve.** Não é um sinal de negociação: nenhum modelo testado, incluindo as referências, superou comprar e manter em retorno ajustado ao risco. O quartil de volatilidade histórica ainda explica mais da volatilidade do mês seguinte (27% contra 15%).
- **Os quatro nomes de regime não são todos confiáveis.** Com dados reais, Risk-Off se comporta como o nome indica; Volatile Trend e Chop não se separam de Calm Trend como os nomes sugerem. Leia o resultado como "Risk-Off ou não".
- **A referência sintética não se aplica mais aos valores padrão.** Os padrões da 2.0 foram ajustados com dados reais e têm desempenho de acaso na série sintética rotulada. Versões anteriores citavam 80,6% nessa série; era um número dentro da amostra e foi retirado.

A calibração por ativo é opcional e acrescenta cerca de um ponto:

```python
from financial_dynamics import FinancialDynamicsPipeline, calibrate_unsupervised

config = calibrate_unsupervised(training_df)        # não precisa de rótulos
results = FinancialDynamicsPipeline(config).run(df)
```

Reproduza os resultados com dados reais com `python scripts/run_real_data_validation.py`.

> **Não é aconselhamento de investimento.** É um software de pesquisa. Rótulos de regime, previsões e sinais são saídas do modelo, fornecidas como estão e sem garantia de exatidão. Não os use como única base de nenhuma decisão de negociação ou investimento.

---

## Por que o Financial Dynamics?

A maioria das ferramentas de deteccao de regime sao redes neurais black-box ou regras simples de threshold. O Financial Dynamics ocupa o ponto ideal: **inferencia bayesiana totalmente transparente** com **engenharia de nivel producao**.

Cada probabilidade e rastreavel. Cada transicao e explicavel. Cada sinal tem uma origem matematica clara.

```
                         ┌─────────────────────────────────┐
                         │     Financial Dynamics Model     │
                         └────────────────┬────────────────┘
                                          │
              ┌───────────────────────────┼───────────────────────────┐
              │                           │                           │
     ┌────────▼────────┐        ┌────────▼────────┐        ┌────────▼────────┐
     │   API Python    │        │   App Streamlit  │        │ Ferramentas CLI │
     │                 │        │                  │        │                 │
     │ pipeline.run()  │        │  3D Interativo   │        │  run_pipeline   │
     │ pipeline.step() │        │  Graficos Live   │        │  run_backtest   │
     │ pipeline.fore-  │        │  Feed de Sinais  │        │  run_calibrate  │
     │   cast()        │        │  Previsoes       │        │  run_benchmark  │
     └─────────────────┘        └──────────────────┘        └─────────────────┘
```

---

## Instalacao

```bash
# Biblioteca principal
pip install financial-dynamics

# Com dados ao vivo (yfinance)
pip install financial-dynamics[data]

# Dashboard completo (Streamlit + Plotly + yfinance)
pip install financial-dynamics[dashboard]

# Tudo incluindo ferramentas de desenvolvimento
pip install financial-dynamics[all]
```

Ou a partir do codigo-fonte:

```bash
git clone https://github.com/jmiaie/financial-dynamics-model.git
cd financial-dynamics-model
pip install -e ".[all]"
```

---

## Inicio Rapido

### Dashboard Interativo

```bash
streamlit run app.py
```

Carregue qualquer ticker (SPY, QQQ, AAPL, BTC-USD) e acompanhe a classificacao de regime em tempo real. Os graficos atualizam instantaneamente, as previsoes sao calculadas automaticamente e os sinais disparam conforme os regimes mudam.

> **Experimente agora:** [financial-dynamics-model.streamlit.app](https://financial-dynamics-model.streamlit.app)

### API Python

```python
from financial_dynamics import FinancialDynamicsPipeline
from financial_dynamics.data_loader import fetch_ohlcv

# Buscar dados e executar o pipeline
df = fetch_ohlcv("SPY", period="1y", interval="1d")
pipeline = FinancialDynamicsPipeline()
results = pipeline.run(df)

# Regime atual + confianca
current = results["risk_adjusted_regime"].iloc[-1]
confidence = results["post_prob_CALM_TREND"].iloc[-1]
print(f"Regime: {current} ({confidence:.1%} de confianca)")

# Prever os proximos 10 periodos
forecast = pipeline.forecast(horizon=10)
print(f"Duracao esperada: {forecast.expected_duration:.1f} periodos")
print(f"Caminho: {' → '.join(r.name for r in forecast.most_likely_path[:5])}")
```

### CLI

```bash
python scripts/run_pipeline.py --symbol SPY --period 1y --interval 1d
python scripts/run_backtest.py --data historical.csv --labels regimes.csv --rolling
python scripts/run_calibration.py --output calibrated.yaml
python scripts/run_benchmark.py --config config/default.yaml
```

---

## Arquitetura do Pipeline

<div align="center">

```
 ╔══════════════════════════════════════════════════════════════╗
 ║                   DADOS BRUTOS OHLCV                        ║
 ╚══════════════════════════╦═══════════════════════════════════╝
                            ▼
 ┌──────────────────────────────────────────────────────────────┐
 │  FASE 0  │ Engenharia de Features                           │
 │          │ 5D normalizado: vol · tendencia · drawdown · corr · choque │
 └──────────────────────────┬───────────────────────────────────┘
                            ▼
 ┌──────────────────────────────────────────────────────────────┐
 │  FASE 1  │ Classificacao por Centroides                     │
 │          │ P(Sᵢ|Xₜ) = exp(−‖Xₜ − Cᵢ‖ / τ) / Z             │
 └──────────────────────────┬───────────────────────────────────┘
                            ▼
 ┌──────────────────────────────────────────────────────────────┐
 │  FASE 2  │ Transicoes Bayesianas de Markov                  │
 │          │ P_post = P_centroide × T[prev, :] / Z            │
 │          │ Prior de Dirichlet · aprendizado online           │
 └──────────────────────────┬───────────────────────────────────┘
                            ▼
 ┌──────────────────────────────────────────────────────────────┐
 │  FASE 3  │ Estabilizacao Temporal                           │
 │          │ Histerese · persistencia · voto majoritario       │
 └──────────────────────────┬───────────────────────────────────┘
                            ▼
 ┌──────────────────────────────────────────────────────────────┐
 │  FASE 4  │ Condicionamento de Risco                         │
 │          │ Confirmacao Risk-Off · sobreextensao · ciclo chop │
 └──────────────────────────┬───────────────────────────────────┘
                            ▼
 ╔══════════════════════════════════════════════════════════════╗
 ║             REGIME + CONFIANCA + PREVISAO                    ║
 ╚══════════════════════════════════════════════════════════════╝
```

</div>

---

## Regimes de Mercado

| Regime | Significado pretendido | O que nove ativos mostram (fora da amostra) | Status |
|---|---|---|---|
| **Calm Trend** | Risco baixo, direcional | O estado padrão, escolhido em 77% dos dias. Volatilidade histórica 16,5%, volatilidade do mês seguinte 17,6%. | Experimental |
| **Volatile Trend** | Muita energia, direcional | Não se distingue de Calm Trend: volatilidade histórica 16,2% contra 16,5%, e maior em apenas quatro dos nove ativos. | Experimental |
| **Chop** | Pouca energia, sem direção | É escolhido em no máximo 1,4% dos dias em cada ativo. | Experimental |
| **Risk-Off** | Risco alto, defensivo | Volatilidade histórica 37,2%, retorno de 60 dias −6,8%. A volatilidade do mês seguinte supera Calm Trend nos nove ativos, e uma queda de 5% ocorre em até um mês em 29% dos dias contra 20%. | **Validado** |

Os centroides iniciais estão em [`config/default.yaml`](../config/default.yaml). A coluna de saída `risk_state` (`RISK_OFF` ou `NOT_RISK_OFF`) é a visão de dois estados suportada. Perfis por ativo: [v2_regime_profile.csv](validation/v2_regime_profile.csv).

---

## Campo de Atratores no Espaco de Fase 3D

A visualizacao 3D interativa projeta o espaco de features 5D em 3 componentes principais, revelando a estrutura geometrica dos regimes de mercado:

<table>
<tr>
<td width="50%">

**Camadas Estruturais**
- Bacias de atracao de regime (envoltoria convexa)
- Elipsoides de covariancia 1.5&sigma;
- Setas de fluxo de transicao de Markov
- Vetores de carga PCA (eixos de features)
- Marcadores de centroide com rotulos

</td>
<td width="50%">

**Camadas Dinamicas**
- Trajetoria codificada por velocidade (teal &rarr; vermelho)
- Marcadores de mudanca de regime nos pontos de transicao
- Halos de distribuicao estacionaria
- Isosuperficie de zona de perigo de volatilidade
- Rastro tipo cometa com decaimento exponencial

</td>
</tr>
</table>

> **10 controles interativos** — ative/desative cada camada independentemente. Arraste para rotacionar, scroll para zoom, passe o mouse para detalhes.

---

## Configuracao

Todos os parametros em [`config/default.yaml`](../config/default.yaml):

```yaml
features:
  volatility_span: 20          # Lookback EWMA
  trend_window: 14             # Janela de regressao linear
  drawdown_window: 60          # Janela de pico movel
  normalization_method: zscore # zscore | minmax
  normalization_window: null   # Janela de normalização: null = todo o histórico, ou as últimas N barras

regimes:
  temperature: 1.0             # Temperatura softmax (menor = mais nitido)

transitions:
  prior_strength: 10.0         # Concentracao do prior de Dirichlet
  learning_rate: 0.05          # Velocidade de atualizacao bayesiana

stabilization:
  hysteresis_threshold: 0.15   # Gap minimo de probabilidade para mudar
  min_persistence_bars: 5      # Periodos antes de confirmar mudanca
  majority_vote_window: 10     # Janela de votacao movel

risk:
  riskoff_confirmation_count: 3  # Estressores necessarios para Risk-Off
  overextension_decay: 0.02      # Taxa de fadiga de regime
  label_mode: held               # held | overlay (comportamento anterior à 2.0)
```

---

## Testes

```bash
pytest tests/ -v                          # Todos os 377 testes
pytest tests/test_phase0_features.py -v   # Engenharia de features
pytest tests/test_pipeline_integration.py # Ponta a ponta
pytest tests/test_stress.py               # Estabilidade numerica
pytest tests/test_visualization.py        # Renderizacao 3D
```

<details>
<summary><strong>Cobertura de Testes por Modulo</strong></summary>

| Modulo | Testes | Cobertura |
|--------|-------:|-----------|
| Fase 0 — Features | 35 | Pipeline principal |
| Fase 1 — Regimes | 20 | Pipeline principal |
| Fase 2 — Transicoes | 25 | Pipeline principal |
| Fase 3 — Estabilizacao | 30 | Pipeline principal |
| Fase 4 — Risco | 22 | Pipeline principal |
| Integracao do Pipeline | 18 | Ponta a ponta |
| Visualizacao | 16 | 2D + 3D |
| Sinais | 12 | Deteccao |
| Estresse / Numerico | 20 | Casos limite |
| Calibracao + Outros | 31 | Ferramentas |

</details>

---

## Estrutura do Projeto

```
src/financial_dynamics/
├── pipeline.py                  # Orquestrador (batch + streaming)
├── types.py                     # Regime, FeatureVector, BarState
├── config.py                    # Config tipada + carregador YAML
├── phase0_features/             # Vol EWMA, tendencia, drawdown, corr, choque
├── phase1_regimes/              # Classificacao softmax por centroides
├── phase2_transitions/          # Aprendizado bayesiano-Dirichlet de Markov
├── phase3_stabilization/        # Histerese, persistencia, voto majoritario
├── phase4_risk/                 # Confirmacao Risk-Off, sobreextensao
├── visualization/               # Espaco de fase 2D/3D, dashboard, trajetoria
├── calibration/                 # Ajuste de centroides, tuning de hiperparametros
├── backtesting/                 # Avaliacao com janela movel
├── benchmarks/                  # Classificadores de referencia
├── forecasting/                 # Previsoes de regime k-passos
├── signals/                     # Deteccao de mudanca de regime / risco
├── data_loader.py               # Integracao com yfinance
└── persistence/                 # Serializacao de estado

app.py                           # Dashboard interativo Streamlit
config/default.yaml              # Todos os parametros ajustaveis
```

---

## Casos de Uso

<table>
<tr>
<td width="50%">

**Fundos de Hedge e Mesas Proprietarias**
- Filtro de regime explicavel para estrategias sistematicas
- Dimensionamento de posicao por regime (escalar vega/delta)
- Alerta antecipado para confirmacao de Risk-Off

**Pesquisadores Quantitativos**
- Deteccao de regime modular e testavel
- Matrizes de transicao aprendidas
- Backtesting multi-ativo

</td>
<td width="50%">

**Gestao de Risco**
- Previsoes de regime transparentes para testes de estresse
- Sinais de contagio multi-ativo
- Alertas em tempo real pre-mudanca de regime

**Fintech e Robo-Advisors**
- Rotulos de regime compreensiveis para o cliente
- Mudancas de alocacao explicaveis
- Rebalanceamento defensivo automatizado

</td>
</tr>
</table>

---

## Deploy

<details>
<summary><strong>Streamlit Cloud (2 minutos)</strong></summary>

```bash
git push origin main
```
Em seguida: [share.streamlit.io](https://share.streamlit.io) &rarr; Conectar repositorio &rarr; Deploy

</details>

<details>
<summary><strong>Docker</strong></summary>

```bash
docker build -t financial-dynamics .
docker run -d -p 8501:8501 --restart unless-stopped financial-dynamics
```

</details>

<details>
<summary><strong>Dominio Personalizado (fdm.micapai.com)</strong></summary>

Consulte [DEPLOYMENT_GUIDE.md](../DEPLOYMENT_GUIDE.md) para configuracao de DNS Porkbun + Streamlit Cloud.

</details>

---

## Documentacao

| Recurso | Descricao |
|---------|-----------|
| [DEPLOYMENT_GUIDE.md](../DEPLOYMENT_GUIDE.md) | Streamlit Cloud, Docker, dominio personalizado |
| [STREAMLIT_QUICK_START.md](../STREAMLIT_QUICK_START.md) | Executar o dashboard localmente |
| [config/default.yaml](../config/default.yaml) | Todos os parametros ajustaveis |
| `scripts/run_pipeline.py --help` | Referencia da CLI |

---

## Contribuindo

Contribuicoes sao bem-vindas. Por favor, abra uma issue primeiro para discutir mudancas significativas.

```bash
git clone https://github.com/jmiaie/financial-dynamics-model.git
cd financial-dynamics-model
pip install -e ".[all]"
pytest tests/ -v
```

---

## Licenca

Licensed under the [Apache License 2.0](../LICENSE). Copyright 2025-2026 Micap AI LLC; see [NOTICE](../NOTICE).
Releases up to and including 1.1.0 were published under the MIT License.

---

<div align="center">

**Desenvolvido por [Micap.AI](https://micap.ai)**

<sub>Python · NumPy · Pandas · SciPy · scikit-learn · Streamlit · Plotly · yfinance · Inferencia Bayesiana · Cadeias de Markov</sub>

<br>

[![GitHub stars](https://img.shields.io/github/stars/jmiaie/financial-dynamics-model?style=social)](https://github.com/jmiaie/financial-dynamics-model)

</div>
