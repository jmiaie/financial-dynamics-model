"""Tests for visualization components."""

import matplotlib
import numpy as np
import pandas as pd
import pytest

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from financial_dynamics.phase1_regimes.regime_definitions import get_default_centroids
from financial_dynamics.pipeline import FinancialDynamicsPipeline
from financial_dynamics.signals import Signal, SignalType
from financial_dynamics.types import Regime
from financial_dynamics.visualization.dashboard import SystemDashboard
from financial_dynamics.visualization.phase_space import PhaseSpacePlotter
from financial_dynamics.visualization.phase_space_3d import build_phase_space_3d
from financial_dynamics.visualization.regime_duration import (
    _extract_regime_runs,
    build_regime_duration_chart,
    build_regime_duration_chart_plotly,
)
from financial_dynamics.visualization.regime_vol_map import (
    build_regime_vol_map,
    build_regime_vol_map_plotly,
)
from financial_dynamics.visualization.signal_timeline import (
    build_signal_timeline,
    build_signal_timeline_plotly,
)
from financial_dynamics.visualization.trajectory import TrajectoryPlotter
from financial_dynamics.visualization.vector_field import VectorFieldPlotter


@pytest.fixture
def sample_features() -> np.ndarray:
    rng = np.random.default_rng(42)
    return rng.random((50, 5))


@pytest.fixture
def sample_regimes() -> list[Regime]:
    return [Regime(i % 4) for i in range(50)]


@pytest.fixture
def sample_centroids() -> np.ndarray:
    return get_default_centroids()


class TestPhaseSpacePlotter:
    def test_plot_generates_figure(self, sample_features, sample_regimes, sample_centroids):
        plotter = PhaseSpacePlotter(sample_centroids)
        fig = plotter.plot(sample_features, sample_regimes)
        assert fig is not None
        plt.close(fig)

    def test_plot_with_provided_axes(self, sample_features, sample_regimes, sample_centroids):
        fig, ax = plt.subplots()
        plotter = PhaseSpacePlotter(sample_centroids)
        result_fig = plotter.plot(sample_features, sample_regimes, ax=ax)
        assert result_fig is fig
        plt.close(fig)


class TestPhaseSpace3D:
    def test_builds_figure(self, sample_features, sample_regimes, sample_centroids):
        fig = build_phase_space_3d(sample_features, sample_regimes, sample_centroids)
        assert fig is not None
        assert len(fig.data) >= 5
        allowed_types = {"scatter3d", "mesh3d", "cone", "isosurface"}
        for trace in fig.data:
            assert trace.type in allowed_types

    def test_animation_frames(self, sample_features, sample_regimes, sample_centroids):
        fig = build_phase_space_3d(sample_features, sample_regimes, sample_centroids, animate=True)
        assert len(fig.frames) > 0

    def test_with_basins_and_arrows(self, sample_features, sample_regimes, sample_centroids):
        confidences = np.linspace(0.4, 0.95, len(sample_features))
        T = np.array(
            [
                [0.85, 0.10, 0.04, 0.01],
                [0.15, 0.70, 0.10, 0.05],
                [0.20, 0.10, 0.65, 0.05],
                [0.05, 0.15, 0.10, 0.70],
            ]
        )
        fig = build_phase_space_3d(
            sample_features,
            sample_regimes,
            sample_centroids,
            confidences=confidences,
            transition_matrix=T,
            show_basins=True,
            show_transition_arrows=True,
        )
        types = [t.type for t in fig.data]
        assert "mesh3d" in types  # regime basins
        assert "cone" in types  # transition arrowheads

    def test_disable_basins_and_arrows(self, sample_features, sample_regimes, sample_centroids):
        T = np.eye(4)
        fig = build_phase_space_3d(
            sample_features,
            sample_regimes,
            sample_centroids,
            transition_matrix=T,
            show_basins=False,
            show_transition_arrows=False,
            show_stationary_halos=False,
            show_loadings=False,
            show_ellipsoids=False,
        )
        types = {t.type for t in fig.data}
        assert "mesh3d" not in types
        assert "cone" not in types

    def test_vol_surface(self, sample_features, sample_regimes, sample_centroids):
        fig = build_phase_space_3d(
            sample_features,
            sample_regimes,
            sample_centroids,
            show_vol_surface=True,
            show_basins=False,
            show_stationary_halos=False,
        )
        types = [t.type for t in fig.data]
        assert "isosurface" in types

    def test_stationary_halos(self, sample_features, sample_regimes, sample_centroids):
        T = np.array(
            [
                [0.85, 0.10, 0.04, 0.01],
                [0.15, 0.70, 0.10, 0.05],
                [0.20, 0.10, 0.65, 0.05],
                [0.05, 0.15, 0.10, 0.70],
            ]
        )
        fig = build_phase_space_3d(
            sample_features,
            sample_regimes,
            sample_centroids,
            transition_matrix=T,
            show_basins=False,
            show_stationary_halos=True,
        )
        types = [t.type for t in fig.data]
        assert "mesh3d" in types

    def test_pca_loadings(self, sample_features, sample_regimes, sample_centroids):
        fig = build_phase_space_3d(
            sample_features,
            sample_regimes,
            sample_centroids,
            show_loadings=True,
            show_basins=False,
            show_stationary_halos=False,
        )
        loading_names = [t.name for t in fig.data if t.name and "Loading" in t.name]
        assert len(loading_names) == 5

    def test_regime_transition_markers(self, sample_centroids):
        rng = np.random.default_rng(99)
        features = rng.random((60, 5))
        regimes = [Regime.CALM_TREND] * 20 + [Regime.RISK_OFF] * 20 + [Regime.CHOP] * 20
        fig = build_phase_space_3d(
            features,
            regimes,
            sample_centroids,
            show_transitions_markers=True,
            show_basins=False,
            show_stationary_halos=False,
            show_loadings=False,
        )
        shift_traces = [t for t in fig.data if t.name and "Regime shifts" in t.name]
        assert len(shift_traces) == 1
        assert len(shift_traces[0].x) == 2  # two transitions

    def test_covariance_ellipsoids(self, sample_features, sample_regimes, sample_centroids):
        fig = build_phase_space_3d(
            sample_features,
            sample_regimes,
            sample_centroids,
            show_ellipsoids=True,
            show_basins=False,
            show_stationary_halos=False,
            show_loadings=False,
        )
        ellipsoid_traces = [t for t in fig.data if t.name and "1σ" in t.name]
        assert len(ellipsoid_traces) >= 1

    def test_velocity_trajectory(self, sample_features, sample_regimes, sample_centroids):
        fig = build_phase_space_3d(
            sample_features,
            sample_regimes,
            sample_centroids,
            show_trajectory=True,
            show_basins=False,
            show_stationary_halos=False,
            show_loadings=False,
        )
        vel_traces = [t for t in fig.data if t.name and "velocity" in t.name]
        assert len(vel_traces) == 1
        assert vel_traces[0].line.showscale is True  # has colorbar


class TestTrajectoryPlotter:
    def test_plot_generates_figure(self, sample_features, sample_regimes, sample_centroids):
        plotter = TrajectoryPlotter()
        fig = plotter.plot(sample_features, sample_regimes, sample_centroids)
        assert fig is not None
        plt.close(fig)


class TestVectorFieldPlotter:
    def test_plot_generates_figure(self, sample_centroids):
        plotter = VectorFieldPlotter()
        tm = np.array(
            [
                [0.7, 0.1, 0.1, 0.1],
                [0.1, 0.6, 0.2, 0.1],
                [0.2, 0.1, 0.5, 0.2],
                [0.1, 0.2, 0.1, 0.6],
            ]
        )
        fig = plotter.plot(sample_centroids, tm)
        assert fig is not None
        plt.close(fig)


class TestSystemDashboard:
    def test_full_dashboard(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        dashboard = SystemDashboard(pipeline)
        fig = dashboard.plot(df, results)
        assert fig is not None
        plt.close(fig)

    def test_save(self, synthetic_ohlcv, tmp_path):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        dashboard = SystemDashboard(pipeline)
        dashboard.plot(df, results)
        output = tmp_path / "test_dashboard.png"
        dashboard.save(str(output))
        assert output.exists()
        plt.close("all")

    def test_warmup_only_results_do_not_crash(self):
        n = 30
        df = pd.DataFrame(
            {
                "open": np.linspace(100, 103, n),
                "high": np.linspace(101, 104, n),
                "low": np.linspace(99, 102, n),
                "close": np.linspace(100.5, 103.5, n),
                "volume": np.full(n, 1000),
            }
        )
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        fig = SystemDashboard(pipeline).plot(df, results)
        assert fig is not None
        plt.close(fig)


class TestRegimeVolMap:
    @pytest.fixture
    def pipeline_results(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        return results, pipeline

    def test_matplotlib_returns_figure(self, pipeline_results):
        results, pipeline = pipeline_results
        fig = build_regime_vol_map(results, pipeline)
        assert isinstance(fig, plt.Figure)
        assert len(fig.axes) >= 4
        plt.close(fig)

    def test_matplotlib_without_pipeline(self, pipeline_results):
        results, _ = pipeline_results
        fig = build_regime_vol_map(results)
        assert isinstance(fig, plt.Figure)
        plt.close(fig)

    def test_matplotlib_insufficient_data(self):
        import pandas as pd

        sparse = pd.DataFrame(
            {
                "risk_adjusted_regime": ["CALM_TREND"] * 3,
                "feat_volatility": [0.1, 0.2, 0.3],
            }
        )
        fig = build_regime_vol_map(sparse)
        assert isinstance(fig, plt.Figure)
        plt.close(fig)

    def test_plotly_returns_dict(self, pipeline_results):
        results, pipeline = pipeline_results
        figures = build_regime_vol_map_plotly(results, pipeline)
        assert isinstance(figures, dict)
        expected_keys = {"vol_violin", "vol_heatmap", "vol_timeseries", "vol_transitions"}
        assert expected_keys == set(figures.keys())

    def test_plotly_figures_have_data(self, pipeline_results):
        results, pipeline = pipeline_results
        figures = build_regime_vol_map_plotly(results, pipeline)
        for key, fig in figures.items():
            assert len(fig.data) >= 1, f"{key} has no traces"

    def test_plotly_insufficient_data(self):
        import pandas as pd

        sparse = pd.DataFrame(
            {
                "risk_adjusted_regime": ["CALM_TREND"] * 3,
                "feat_volatility": [0.1, 0.2, 0.3],
            }
        )
        figures = build_regime_vol_map_plotly(sparse)
        assert figures == {}

    def test_warmup_only_pipeline_output_does_not_keyerror(self):
        n = 30
        df = pd.DataFrame(
            {
                "open": np.linspace(100, 103, n),
                "high": np.linspace(101, 104, n),
                "low": np.linspace(99, 102, n),
                "close": np.linspace(100.5, 103.5, n),
                "volume": np.full(n, 1000),
            }
        )
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        fig = build_regime_vol_map(results, pipeline)
        assert isinstance(fig, plt.Figure)
        plt.close(fig)
        assert build_regime_vol_map_plotly(results, pipeline) == {}

    def test_missing_feature_column_does_not_keyerror(self):
        sparse = pd.DataFrame({"risk_adjusted_regime": ["CALM_TREND"] * 20})
        fig = build_regime_vol_map(sparse)
        assert isinstance(fig, plt.Figure)
        plt.close(fig)
        assert build_regime_vol_map_plotly(sparse) == {}

    def test_plotly_dark_template(self, pipeline_results):
        results, pipeline = pipeline_results
        figures = build_regime_vol_map_plotly(results, pipeline)
        for key, fig in figures.items():
            assert fig.layout.template.layout.paper_bgcolor is not None or "plotly_dark" in str(
                fig.layout.template
            ), f"{key} not dark themed"

    def test_exports_available(self):
        from financial_dynamics.visualization import (
            build_regime_vol_map,
            build_regime_vol_map_plotly,
        )

        assert callable(build_regime_vol_map)
        assert callable(build_regime_vol_map_plotly)


class TestRegimeDuration:
    @pytest.fixture
    def pipeline_results(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        return results, pipeline

    def test_matplotlib_returns_figure(self, pipeline_results):
        results, _ = pipeline_results
        fig = build_regime_duration_chart(results)
        assert isinstance(fig, plt.Figure)
        assert len(fig.axes) >= 3
        plt.close(fig)

    def test_matplotlib_insufficient_data(self):
        import pandas as pd

        sparse = pd.DataFrame({"risk_adjusted_regime": ["CALM_TREND"] * 3})
        fig = build_regime_duration_chart(sparse)
        assert isinstance(fig, plt.Figure)
        plt.close(fig)

    def test_plotly_returns_dict(self, pipeline_results):
        results, _ = pipeline_results
        figures = build_regime_duration_chart_plotly(results)
        assert isinstance(figures, dict)
        expected_keys = {"avg_duration", "duration_dist", "timeline"}
        assert expected_keys == set(figures.keys())

    def test_plotly_figures_have_data(self, pipeline_results):
        results, _ = pipeline_results
        figures = build_regime_duration_chart_plotly(results)
        for key, fig in figures.items():
            assert len(fig.data) >= 1, f"{key} has no traces"

    def test_plotly_insufficient_data(self):
        import pandas as pd

        sparse = pd.DataFrame({"risk_adjusted_regime": ["CALM_TREND"] * 3})
        figures = build_regime_duration_chart_plotly(sparse)
        assert figures == {}

    def test_extract_regime_runs(self):
        data = pd.DataFrame(
            {
                "risk_adjusted_regime": [
                    "CALM_TREND",
                    "CALM_TREND",
                    "CALM_TREND",
                    "VOLATILE_TREND",
                    "VOLATILE_TREND",
                    "CHOP",
                ]
            }
        )
        runs = _extract_regime_runs(data)
        assert len(runs) == 3
        assert runs[0]["regime"] == "CALM_TREND"
        assert runs[0]["duration"] == 3
        assert runs[1]["regime"] == "VOLATILE_TREND"
        assert runs[1]["duration"] == 2
        assert runs[2]["regime"] == "CHOP"
        assert runs[2]["duration"] == 1

    def test_extract_regime_runs_single(self):
        data = pd.DataFrame({"risk_adjusted_regime": ["RISK_OFF"] * 20})
        runs = _extract_regime_runs(data)
        assert len(runs) == 1
        assert runs[0]["duration"] == 20

    def test_extract_regime_runs_empty(self):
        data = pd.DataFrame({"risk_adjusted_regime": pd.Series([], dtype=str)})
        runs = _extract_regime_runs(data)
        assert runs == []

    def test_matplotlib_full_pipeline(self, pipeline_results):
        results, _ = pipeline_results
        fig = build_regime_duration_chart(results)
        assert isinstance(fig, plt.Figure)
        titles = [ax.get_title() for ax in fig.axes]
        assert any("Duration" in t or "Timeline" in t for t in titles)
        plt.close(fig)

    def test_plotly_dark_template(self, pipeline_results):
        results, _ = pipeline_results
        figures = build_regime_duration_chart_plotly(results)
        for key, fig in figures.items():
            bg = fig.layout.template.layout.paper_bgcolor
            assert bg is not None or "rgb(17,17,17)" in str(fig.layout.template), (
                f"{key} not dark themed"
            )

    def test_exports_available(self):
        from financial_dynamics.visualization import (
            build_regime_duration_chart,
            build_regime_duration_chart_plotly,
        )

        assert callable(build_regime_duration_chart)
        assert callable(build_regime_duration_chart_plotly)


class TestSignalTimeline:
    @pytest.fixture
    def pipeline_with_signals(self, synthetic_ohlcv):
        from financial_dynamics.signals.detector import SignalDetector
        from financial_dynamics.types import BarState, RegimeProbabilities

        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)

        detector = SignalDetector()
        signals = []
        for idx, row in results.iterrows():
            bar_state = BarState(
                timestamp=idx,
                ohlcv=row.to_dict(),
                stabilized_regime=Regime[row["stabilized_regime"]]
                if pd.notna(row.get("stabilized_regime"))
                else None,
                risk_adjusted_regime=Regime[row["risk_adjusted_regime"]]
                if pd.notna(row.get("risk_adjusted_regime"))
                else None,
            )
            prob_cols = [f"post_prob_{r.name}" for r in Regime]
            if all(col in row.index for col in prob_cols):
                bar_state.posterior_probabilities = RegimeProbabilities(probs=row[prob_cols].values)
            signals.extend(detector.check(bar_state))

        return results, signals

    def test_matplotlib_returns_figure(self, pipeline_with_signals):
        results, signals = pipeline_with_signals
        fig = build_signal_timeline(results, signals)
        assert isinstance(fig, plt.Figure)
        assert len(fig.axes) >= 2
        plt.close(fig)

    def test_matplotlib_empty_signals(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        fig = build_signal_timeline(results, [])
        assert isinstance(fig, plt.Figure)
        plt.close(fig)

    def test_matplotlib_uses_detector_bar_index(self):
        results = pd.DataFrame(
            {
                "feat_volatility": [0.1, 0.2, 0.3],
                "risk_adjusted_regime": ["CALM_TREND"] * 3,
            },
            index=[10, 20, 30],
        )
        signals = [
            Signal(
                SignalType.REGIME_CHANGE,
                Regime.VOLATILE_TREND,
                Regime.CALM_TREND,
                0.8,
                "changed",
                bar_index=2,
            )
        ]

        fig = build_signal_timeline(results, signals)

        marker_offsets = fig.axes[0].collections[0].get_offsets()
        assert marker_offsets[0, 0] == 20
        assert marker_offsets[0, 1] == 0.2
        plt.close(fig)

    def test_plotly_returns_dict(self, pipeline_with_signals):
        results, signals = pipeline_with_signals
        figures = build_signal_timeline_plotly(results, signals)
        assert isinstance(figures, dict)
        if signals:
            assert "price_signals" in figures
            assert "event_scatter" in figures

    def test_plotly_empty_signals(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        figures = build_signal_timeline_plotly(results, [])
        assert figures == {}

    def test_plotly_uses_detector_bar_index_for_latest_bar(self):
        results = pd.DataFrame(
            {"feat_volatility": [0.1, 0.2, 0.3]},
            index=[10, 20, 30],
        )
        signals = [
            Signal(
                SignalType.REGIME_CHANGE,
                Regime.VOLATILE_TREND,
                Regime.CALM_TREND,
                0.8,
                "changed",
                bar_index=3,
            )
        ]

        figures = build_signal_timeline_plotly(results, signals)

        marker_trace = figures["price_signals"].data[1]
        assert list(marker_trace.x) == [30]
        assert list(marker_trace.y) == [0.3]

    def test_plotly_dark_template(self, pipeline_with_signals):
        results, signals = pipeline_with_signals
        figures = build_signal_timeline_plotly(results, signals)
        for key, fig in figures.items():
            bg = fig.layout.template.layout.paper_bgcolor
            assert bg is not None or "rgb(17,17,17)" in str(fig.layout.template), (
                f"{key} not dark themed"
            )

    def test_exports_available(self):
        from financial_dynamics.visualization import (
            build_signal_timeline,
            build_signal_timeline_plotly,
        )

        assert callable(build_signal_timeline)
        assert callable(build_signal_timeline_plotly)


def _regime_names(results: pd.DataFrame) -> list[str | None]:
    column = results["risk_adjusted_regime"].tolist()
    return [None if pd.isna(value) else str(value) for value in column]


class TestStreamlitPipelineIsolation:
    def test_each_call_gets_an_independent_pipeline(self, synthetic_ohlcv):
        from app import get_pipeline

        df, _ = synthetic_ohlcv
        first = get_pipeline()
        second = get_pipeline()
        assert first is not second

        first.run(df)
        assert first._bar_count == len(df)
        assert first.forecast() is not None
        assert second._bar_count == 0
        assert second.forecast() is None

    def test_concurrent_runs_match_their_own_data(self, calm_trend_data, volatile_trend_data):
        import threading

        from app import get_pipeline

        frames = {"calm": calm_trend_data, "volatile": volatile_trend_data}
        sequential = {
            name: _regime_names(get_pipeline().run(frame)) for name, frame in frames.items()
        }
        concurrent: dict[str, list[str | None]] = {}
        barrier = threading.Barrier(2)

        def _run(name: str) -> None:
            barrier.wait()
            concurrent[name] = _regime_names(get_pipeline().run(frames[name]))

        threads = [threading.Thread(target=_run, args=(name,)) for name in frames]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert concurrent == sequential


class TestStreamlitRegimeHeader:
    def test_warmup_only_does_not_raise(self):
        from app import _latest_regime_confidence, plot_features, plot_regime_probabilities

        n = 30
        df = pd.DataFrame(
            {
                "open": np.linspace(100, 103, n),
                "high": np.linspace(101, 104, n),
                "low": np.linspace(99, 102, n),
                "close": np.linspace(100.5, 103.5, n),
                "volume": np.full(n, 1000),
            }
        )
        results = FinancialDynamicsPipeline().run(df)
        regime, confidence = _latest_regime_confidence(results)
        assert regime is None
        assert confidence == 0.0
        assert plot_features(results) is None
        assert plot_regime_probabilities(results) is None

    def test_trailing_nan_uses_last_classified(self, synthetic_ohlcv):
        from app import _latest_regime_confidence

        df, _ = synthetic_ohlcv
        df = df.copy()
        df.loc[df.index[-1], "close"] = np.nan
        results = FinancialDynamicsPipeline().run(df)
        regime, confidence = _latest_regime_confidence(results)
        assert regime is not None
        assert 0.0 <= confidence <= 1.0
        last_valid = results["risk_adjusted_regime"].dropna().iloc[-1]
        assert regime.name == last_valid
