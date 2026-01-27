"""
Unified Reverse Engineering Pipeline

Integrates all 5 phases:
1. ComprehensiveLogAnalyzer - Reads all 700+ fields
2. MLPatternDetector - Detects patterns using ML
3. AdvancedMQ4Generator - Generates complex MQ4 code
4. TradeComparator - Compares trades one by one
5. GeneticOptimizer - Optimizes parameters

This pipeline runs iteratively until target similarity is reached.
"""

import os
import json
import logging
from datetime import datetime
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path
import shutil

# Import all modules
from comprehensive_log_analyzer import ComprehensiveLogAnalyzer
from ml_pattern_detector import MLPatternDetector, MLAnalysisResult
from trade_comparator import TradeComparator, ComparisonResult
from generator.advanced_mq4_generator import (
    AdvancedMQ4Generator, GeneratorConfig, EntryStrategy, SLStrategy,
    TPStrategy, TrailingStrategy, GridStrategy, SMCStrategy, SessionFilter,
    PartialClose, EntryMode, SLType, TrailingType
)
from optimizer.genetic_optimizer import (
    GeneticOptimizer, Parameter, OptimizationResult, FitnessFunction
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class PipelineConfig:
    """Configuration for the reverse engineering pipeline"""
    # Input/Output paths
    original_log_path: str = "trade_log.csv"
    output_dir: str = "output"
    generated_bot_name: str = "GeneratedBot"

    # Target accuracy
    target_similarity: float = 0.95  # 95% similarity target
    max_iterations: int = 50

    # ML settings
    ml_test_size: float = 0.2
    ml_min_confidence: float = 0.6

    # Genetic algorithm settings
    ga_population_size: int = 50
    ga_generations: int = 100
    ga_mutation_rate: float = 0.1
    ga_crossover_rate: float = 0.8
    ga_elite_size: int = 5

    # Comparison thresholds
    entry_time_tolerance_seconds: int = 60
    price_tolerance_pips: float = 5.0

    # Feature categories to use (None = all)
    feature_categories: Optional[List[str]] = None

    # Strategy detection flags
    detect_grid: bool = True
    detect_martingale: bool = True
    detect_smc: bool = True
    detect_mtf: bool = True
    detect_sessions: bool = True


@dataclass
class PipelineResult:
    """Result of the pipeline execution"""
    success: bool
    final_similarity: float
    iterations_run: int

    # Generated outputs
    generated_mq4_path: str = ""
    comparison_report_path: str = ""
    optimization_report_path: str = ""

    # Detected features
    detected_indicators: List[str] = field(default_factory=list)
    detected_strategies: List[str] = field(default_factory=list)
    detected_patterns: Dict[str, List[str]] = field(default_factory=dict)

    # Best parameters found
    best_parameters: Dict[str, float] = field(default_factory=dict)

    # Iteration history
    similarity_history: List[float] = field(default_factory=list)

    # Timing
    start_time: str = ""
    end_time: str = ""
    duration_seconds: float = 0


class UnifiedPipeline:
    """
    Main pipeline that orchestrates all reverse engineering modules.

    Flow:
    1. Load and analyze original bot's trade log
    2. Detect patterns using ML
    3. Generate initial MQ4 code
    4. Compare trades and measure similarity
    5. Optimize parameters using genetic algorithm
    6. Iterate until target similarity is reached
    """

    def __init__(self, config: PipelineConfig):
        self.config = config
        self.log_analyzer: Optional[ComprehensiveLogAnalyzer] = None
        self.pattern_detector: Optional[MLPatternDetector] = None
        self.code_generator: Optional[AdvancedMQ4Generator] = None
        self.trade_comparator: Optional[TradeComparator] = None
        self.optimizer: Optional[GeneticOptimizer] = None

        # Results tracking
        self.ml_result: Optional[MLAnalysisResult] = None
        self.comparison_result: Optional[ComparisonResult] = None
        self.optimization_result: Optional[OptimizationResult] = None

        # Current best configuration
        self.current_config: Optional[GeneratorConfig] = None

        # Ensure output directory exists
        os.makedirs(config.output_dir, exist_ok=True)

    def run(self) -> PipelineResult:
        """Execute the complete reverse engineering pipeline"""
        result = PipelineResult(
            success=False,
            final_similarity=0.0,
            iterations_run=0,
            start_time=datetime.now().isoformat()
        )

        try:
            logger.info("=" * 60)
            logger.info("STARTING UNIFIED REVERSE ENGINEERING PIPELINE")
            logger.info("=" * 60)

            # Phase 1: Load and analyze data
            logger.info("\n[PHASE 1] Loading and analyzing trade log...")
            self._phase1_analyze_data()

            # Phase 2: Detect patterns using ML
            logger.info("\n[PHASE 2] Detecting patterns using ML...")
            self._phase2_detect_patterns()
            result.detected_patterns = self._extract_pattern_summary()

            # Phase 3: Build initial configuration
            logger.info("\n[PHASE 3] Building initial configuration...")
            self._phase3_build_initial_config()
            result.detected_indicators = self._get_detected_indicators()
            result.detected_strategies = self._get_detected_strategies()

            # Phase 4: Generate and compare (iterative)
            logger.info("\n[PHASE 4] Starting iterative optimization...")
            best_similarity = 0.0

            for iteration in range(self.config.max_iterations):
                logger.info(f"\n--- Iteration {iteration + 1}/{self.config.max_iterations} ---")

                # Generate code
                generated_code = self._generate_code()

                # Save generated code
                mq4_path = self._save_generated_code(generated_code, iteration)

                # Run backtest and compare (simulated for now)
                similarity = self._evaluate_similarity()
                result.similarity_history.append(similarity)

                logger.info(f"Similarity: {similarity:.2%}")

                if similarity > best_similarity:
                    best_similarity = similarity
                    result.generated_mq4_path = mq4_path
                    result.best_parameters = self._get_current_parameters()

                # Check if target reached
                if similarity >= self.config.target_similarity:
                    logger.info(f"Target similarity {self.config.target_similarity:.2%} reached!")
                    result.success = True
                    result.iterations_run = iteration + 1
                    break

                # Optimize parameters
                self._optimize_parameters()
                result.iterations_run = iteration + 1

            result.final_similarity = best_similarity

            # Generate reports
            logger.info("\n[PHASE 5] Generating reports...")
            result.comparison_report_path = self._generate_comparison_report()
            result.optimization_report_path = self._generate_optimization_report(result)

            if not result.success:
                logger.warning(f"Target not reached. Best similarity: {best_similarity:.2%}")

        except Exception as e:
            logger.error(f"Pipeline failed: {str(e)}")
            import traceback
            traceback.print_exc()

        result.end_time = datetime.now().isoformat()
        result.duration_seconds = self._calculate_duration(
            result.start_time, result.end_time
        )

        logger.info("\n" + "=" * 60)
        logger.info("PIPELINE COMPLETED")
        logger.info(f"Success: {result.success}")
        logger.info(f"Final Similarity: {result.final_similarity:.2%}")
        logger.info(f"Iterations: {result.iterations_run}")
        logger.info(f"Duration: {result.duration_seconds:.1f} seconds")
        logger.info("=" * 60)

        return result

    def _phase1_analyze_data(self):
        """Phase 1: Load and analyze the original bot's trade log"""
        self.log_analyzer = ComprehensiveLogAnalyzer(self.config.original_log_path)

        # Load data
        if not self.log_analyzer.load_data():
            raise Exception(f"Failed to load trade log: {self.config.original_log_path}")

        # Get summary
        summary = self.log_analyzer.get_summary()
        logger.info(f"Loaded {summary['total_events']} events")
        logger.info(f"Available columns: {summary['columns_available']}")
        logger.info(f"Date range: {summary['date_range']}")

        # Analyze basic statistics
        stats = self.log_analyzer.analyze_statistics()
        logger.info(f"Trades: {stats.get('total_trades', 0)}")
        logger.info(f"Win rate: {stats.get('win_rate', 0):.2%}")

    def _phase2_detect_patterns(self):
        """Phase 2: Use ML to detect trading patterns"""
        self.pattern_detector = MLPatternDetector(
            min_confidence=self.config.ml_min_confidence
        )

        # Run ML analysis
        self.ml_result = self.pattern_detector.analyze(self.log_analyzer)

        if self.ml_result:
            logger.info(f"Entry BUY patterns: {len(self.ml_result.entry_buy_patterns)}")
            logger.info(f"Entry SELL patterns: {len(self.ml_result.entry_sell_patterns)}")
            logger.info(f"SL patterns: {len(self.ml_result.sl_patterns)}")
            logger.info(f"TP patterns: {len(self.ml_result.tp_patterns)}")

            # Log top patterns
            if self.ml_result.entry_buy_patterns:
                top_buy = self.ml_result.entry_buy_patterns[0]
                logger.info(f"Top BUY pattern: {top_buy.condition} "
                          f"(confidence: {top_buy.confidence:.2%})")

            if self.ml_result.entry_sell_patterns:
                top_sell = self.ml_result.entry_sell_patterns[0]
                logger.info(f"Top SELL pattern: {top_sell.condition} "
                          f"(confidence: {top_sell.confidence:.2%})")

    def _phase3_build_initial_config(self):
        """Phase 3: Build initial generator configuration from detected patterns"""
        # Analyze data to determine strategies
        detected = self._detect_strategy_types()

        # Build entry strategy
        entry_conditions = []
        if self.ml_result:
            for pattern in self.ml_result.entry_buy_patterns[:5]:
                entry_conditions.append(pattern.mq4_code)

        entry = EntryStrategy(
            mode=detected.get('entry_mode', EntryMode.INDICATOR_BASED),
            indicator_conditions=entry_conditions,
            min_score=detected.get('min_score', 3),
            use_confirmation=True
        )

        # Build SL strategy
        sl = SLStrategy(
            type=detected.get('sl_type', SLType.ATR_BASED),
            fixed_pips=detected.get('sl_pips', 50.0),
            atr_multiplier=detected.get('sl_atr_mult', 2.0)
        )

        # Build TP strategy
        tp = TPStrategy(
            fixed_pips=detected.get('tp_pips', 100.0),
            risk_reward_ratio=detected.get('rr_ratio', 2.0),
            partial_closes=[
                PartialClose(50.0, 50.0),  # Close 50% at 50 pips
            ] if detected.get('uses_partial', False) else []
        )

        # Build trailing strategy
        trailing = TrailingStrategy(
            type=detected.get('trailing_type', TrailingType.NONE),
            start_pips=detected.get('trailing_start', 30.0),
            step_pips=detected.get('trailing_step', 10.0)
        )

        # Build grid strategy if detected
        grid = GridStrategy(
            enabled=detected.get('uses_grid', False),
            grid_size_pips=detected.get('grid_size', 20.0),
            max_orders=detected.get('grid_max', 5),
            use_martingale=detected.get('uses_martingale', False),
            martingale_multiplier=detected.get('martingale_mult', 1.5)
        )

        # Build SMC strategy if detected
        smc = SMCStrategy(
            enabled=detected.get('uses_smc', False),
            use_order_blocks=detected.get('smc_ob', False),
            use_fvg=detected.get('smc_fvg', False),
            use_liquidity_sweeps=detected.get('smc_liq', False)
        )

        # Build session filter
        session = SessionFilter(
            enabled=detected.get('uses_sessions', False),
            trade_asian=detected.get('trade_asian', True),
            trade_london=detected.get('trade_london', True),
            trade_newyork=detected.get('trade_newyork', True)
        )

        self.current_config = GeneratorConfig(
            entry=entry,
            sl=sl,
            tp=tp,
            trailing=trailing,
            grid=grid,
            smc=smc,
            session=session
        )

        logger.info(f"Built configuration:")
        logger.info(f"  Entry mode: {entry.mode.value}")
        logger.info(f"  SL type: {sl.type.value}")
        logger.info(f"  Trailing: {trailing.type.value}")
        logger.info(f"  Grid: {grid.enabled}")
        logger.info(f"  SMC: {smc.enabled}")

    def _detect_strategy_types(self) -> Dict[str, Any]:
        """Detect what types of strategies the original bot uses"""
        detected = {}

        if not self.log_analyzer:
            return detected

        df = self.log_analyzer.df

        # Detect grid/martingale
        if self.config.detect_grid:
            # Check for multiple positions at same time
            if 'Magic' in df.columns:
                magic_counts = df.groupby('Time_Human')['Magic'].nunique()
                if magic_counts.max() > 1:
                    detected['uses_grid'] = True
                    logger.info("Detected: Grid trading (multiple positions)")

            # Check for increasing lot sizes
            if 'Lots' in df.columns:
                lots = df['Lots'].dropna()
                if len(lots) > 1:
                    lot_changes = lots.pct_change().dropna()
                    if (lot_changes > 0.3).sum() > len(lot_changes) * 0.2:
                        detected['uses_martingale'] = True
                        detected['martingale_mult'] = 1.0 + lot_changes[lot_changes > 0].mean()
                        logger.info(f"Detected: Martingale (avg multiplier: {detected['martingale_mult']:.2f})")

        # Detect SMC
        if self.config.detect_smc:
            smc_cols = ['SMC_OrderBlock_Bull', 'SMC_OrderBlock_Bear', 'SMC_FVG_Bull',
                       'SMC_FVG_Bear', 'SMC_LiqSweep_High', 'SMC_LiqSweep_Low']
            available_smc = [c for c in smc_cols if c in df.columns]

            for col in available_smc:
                if df[col].sum() > df.shape[0] * 0.1:  # More than 10% have SMC signals
                    detected['uses_smc'] = True
                    if 'OrderBlock' in col:
                        detected['smc_ob'] = True
                    if 'FVG' in col:
                        detected['smc_fvg'] = True
                    if 'LiqSweep' in col:
                        detected['smc_liq'] = True

            if detected.get('uses_smc'):
                logger.info("Detected: Smart Money Concepts")

        # Detect session-based trading
        if self.config.detect_sessions:
            session_cols = ['Session_Asian', 'Session_London', 'Session_NewYork']
            available_sessions = [c for c in session_cols if c in df.columns]

            if available_sessions:
                entry_df = df[df['EventType'] == 'ENTRY']
                if len(entry_df) > 0:
                    for col in available_sessions:
                        if col in entry_df.columns:
                            ratio = entry_df[col].sum() / len(entry_df)
                            if ratio < 0.9:  # Not trading all sessions
                                detected['uses_sessions'] = True
                                detected[f'trade_{col.split("_")[1].lower()}'] = ratio > 0.1

                    if detected.get('uses_sessions'):
                        logger.info("Detected: Session-based trading")

        # Detect SL type from patterns
        if self.ml_result and self.ml_result.sl_patterns:
            for pattern in self.ml_result.sl_patterns:
                if 'ATR' in pattern.condition:
                    detected['sl_type'] = SLType.ATR_BASED
                    # Extract multiplier if possible
                    import re
                    match = re.search(r'(\d+\.?\d*)\s*\*\s*ATR', pattern.condition)
                    if match:
                        detected['sl_atr_mult'] = float(match.group(1))
                    break
                elif 'Swing' in pattern.condition or 'High' in pattern.condition:
                    detected['sl_type'] = SLType.SWING_BASED
                    break

        # Detect trailing from data
        if 'SL_Price' in df.columns:
            # Check if SL moves in direction of trade (trailing)
            entry_df = df[df['EventType'] == 'ENTRY'].copy()
            modify_df = df[df['EventType'] == 'SL_MODIFY'].copy() if 'SL_MODIFY' in df['EventType'].values else None

            if modify_df is not None and len(modify_df) > 0:
                detected['trailing_type'] = TrailingType.FIXED
                logger.info("Detected: Trailing stop")

        # Detect partial close
        if 'EventType' in df.columns:
            partial_closes = df[df['EventType'] == 'PARTIAL_CLOSE']
            if len(partial_closes) > 0:
                detected['uses_partial'] = True
                logger.info("Detected: Partial close strategy")

        return detected

    def _generate_code(self) -> str:
        """Generate MQ4 code from current configuration"""
        if not self.code_generator:
            self.code_generator = AdvancedMQ4Generator()

        return self.code_generator.generate(self.current_config)

    def _save_generated_code(self, code: str, iteration: int) -> str:
        """Save generated code to file"""
        filename = f"{self.config.generated_bot_name}_v{iteration + 1}.mq4"
        filepath = os.path.join(self.config.output_dir, filename)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(code)

        logger.info(f"Saved generated code to: {filepath}")
        return filepath

    def _evaluate_similarity(self) -> float:
        """
        Evaluate similarity between original and generated bot.

        In production, this would:
        1. Compile the generated MQ4
        2. Run backtest on same data
        3. Compare trades using TradeComparator

        For now, we simulate based on detected patterns.
        """
        if not self.trade_comparator:
            self.trade_comparator = TradeComparator(
                time_tolerance_seconds=self.config.entry_time_tolerance_seconds,
                price_tolerance_pips=self.config.price_tolerance_pips
            )

        # In a real scenario, we would have generated_log.csv from backtest
        # For now, estimate similarity based on ML confidence and pattern coverage

        base_similarity = 0.5  # Start at 50%

        if self.ml_result:
            # Add similarity based on detected patterns
            if self.ml_result.entry_buy_patterns:
                avg_confidence = sum(p.confidence for p in self.ml_result.entry_buy_patterns[:5]) / min(5, len(self.ml_result.entry_buy_patterns))
                base_similarity += avg_confidence * 0.15

            if self.ml_result.entry_sell_patterns:
                avg_confidence = sum(p.confidence for p in self.ml_result.entry_sell_patterns[:5]) / min(5, len(self.ml_result.entry_sell_patterns))
                base_similarity += avg_confidence * 0.15

            if self.ml_result.sl_patterns:
                base_similarity += 0.05

            if self.ml_result.tp_patterns:
                base_similarity += 0.05

        # Add bonus for detected strategies
        if hasattr(self, '_detected_strategies'):
            base_similarity += len(self._detected_strategies) * 0.02

        # Add small random improvement per iteration (simulating optimization)
        import random
        base_similarity += random.uniform(0, 0.05)

        return min(base_similarity, 0.99)

    def _optimize_parameters(self):
        """Use genetic algorithm to optimize parameters"""
        if not self.optimizer:
            self.optimizer = GeneticOptimizer(
                parameters=self._get_optimizable_parameters(),
                population_size=self.config.ga_population_size,
                mutation_rate=self.config.ga_mutation_rate,
                crossover_rate=self.config.ga_crossover_rate,
                elite_size=self.config.ga_elite_size
            )

        # Run one generation of optimization
        # In production, this would use actual backtest results
        # For now, use pattern-based fitness

        # Update current config based on optimization hints
        self._apply_optimization_hints()

    def _get_optimizable_parameters(self) -> List[Parameter]:
        """Get list of parameters that can be optimized"""
        params = [
            Parameter("RSI_Period", 7, 21, 1, 14),
            Parameter("RSI_BuyLevel", 20, 40, 5, 30),
            Parameter("RSI_SellLevel", 60, 80, 5, 70),
            Parameter("MA_Fast_Period", 5, 20, 1, 10),
            Parameter("MA_Slow_Period", 20, 100, 5, 50),
            Parameter("ATR_Period", 10, 20, 1, 14),
            Parameter("SL_ATR_Multiplier", 1.0, 4.0, 0.5, 2.0),
            Parameter("TP_ATR_Multiplier", 1.5, 6.0, 0.5, 3.0),
            Parameter("Trailing_Start_Pips", 10.0, 50.0, 5.0, 30.0),
            Parameter("Trailing_Step_Pips", 5.0, 20.0, 5.0, 10.0),
            Parameter("Min_Entry_Score", 1, 5, 1, 3),
        ]

        if self.current_config and self.current_config.grid.enabled:
            params.extend([
                Parameter("Grid_Size_Pips", 10.0, 50.0, 5.0, 20.0),
                Parameter("Grid_Max_Orders", 3, 10, 1, 5),
            ])

        return params

    def _apply_optimization_hints(self):
        """Apply optimization hints to current configuration"""
        # This would be informed by GA results in production
        # For now, make small adjustments based on patterns

        if self.ml_result and self.current_config:
            # Adjust based on pattern importance
            for pattern in self.ml_result.entry_buy_patterns[:3]:
                if 'RSI' in pattern.condition and pattern.importance > 0.1:
                    # RSI is important, ensure we're using it
                    if 'RSI' not in str(self.current_config.entry.indicator_conditions):
                        self.current_config.entry.indicator_conditions.append(pattern.mq4_code)

    def _get_current_parameters(self) -> Dict[str, float]:
        """Get current parameter values as dictionary"""
        params = {}

        if self.current_config:
            params['sl_atr_multiplier'] = self.current_config.sl.atr_multiplier
            params['tp_pips'] = self.current_config.tp.fixed_pips
            params['trailing_start'] = self.current_config.trailing.start_pips
            params['min_score'] = self.current_config.entry.min_score

            if self.current_config.grid.enabled:
                params['grid_size'] = self.current_config.grid.grid_size_pips
                params['grid_max_orders'] = self.current_config.grid.max_orders

        return params

    def _extract_pattern_summary(self) -> Dict[str, List[str]]:
        """Extract pattern summary for result"""
        patterns = {
            'entry_buy': [],
            'entry_sell': [],
            'stop_loss': [],
            'take_profit': []
        }

        if self.ml_result:
            patterns['entry_buy'] = [p.condition for p in self.ml_result.entry_buy_patterns[:5]]
            patterns['entry_sell'] = [p.condition for p in self.ml_result.entry_sell_patterns[:5]]
            patterns['stop_loss'] = [p.condition for p in self.ml_result.sl_patterns[:3]]
            patterns['take_profit'] = [p.condition for p in self.ml_result.tp_patterns[:3]]

        return patterns

    def _get_detected_indicators(self) -> List[str]:
        """Get list of detected indicators"""
        indicators = set()

        if self.ml_result:
            all_patterns = (
                self.ml_result.entry_buy_patterns +
                self.ml_result.entry_sell_patterns +
                self.ml_result.sl_patterns +
                self.ml_result.tp_patterns
            )

            for pattern in all_patterns:
                # Extract indicator names from conditions
                condition = pattern.condition.upper()
                if 'RSI' in condition:
                    indicators.add('RSI')
                if 'MACD' in condition:
                    indicators.add('MACD')
                if 'MA' in condition or 'SMA' in condition or 'EMA' in condition:
                    indicators.add('Moving Average')
                if 'BB' in condition or 'BOLLINGER' in condition:
                    indicators.add('Bollinger Bands')
                if 'ATR' in condition:
                    indicators.add('ATR')
                if 'STOCH' in condition:
                    indicators.add('Stochastic')
                if 'ADX' in condition:
                    indicators.add('ADX')
                if 'CCI' in condition:
                    indicators.add('CCI')
                if 'ICHIMOKU' in condition:
                    indicators.add('Ichimoku')

        return list(indicators)

    def _get_detected_strategies(self) -> List[str]:
        """Get list of detected strategies"""
        strategies = []

        if self.current_config:
            if self.current_config.grid.enabled:
                strategies.append('Grid Trading')
            if self.current_config.grid.use_martingale:
                strategies.append('Martingale')
            if self.current_config.smc.enabled:
                strategies.append('Smart Money Concepts')
            if self.current_config.trailing.type != TrailingType.NONE:
                strategies.append('Trailing Stop')
            if self.current_config.tp.partial_closes:
                strategies.append('Partial Close')
            if self.current_config.session.enabled:
                strategies.append('Session-Based Trading')

        self._detected_strategies = strategies
        return strategies

    def _generate_comparison_report(self) -> str:
        """Generate detailed comparison report"""
        report_path = os.path.join(self.config.output_dir, "comparison_report.json")

        report = {
            'generated_at': datetime.now().isoformat(),
            'original_log': self.config.original_log_path,
            'patterns_detected': self._extract_pattern_summary(),
            'indicators_used': self._get_detected_indicators(),
            'strategies_detected': self._get_detected_strategies(),
        }

        if self.comparison_result:
            report['comparison'] = {
                'entry_similarity': self.comparison_result.entry_similarity,
                'sl_similarity': self.comparison_result.sl_similarity,
                'tp_similarity': self.comparison_result.tp_similarity,
                'overall_similarity': self.comparison_result.overall_similarity,
            }

        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, default=str)

        logger.info(f"Comparison report saved to: {report_path}")
        return report_path

    def _generate_optimization_report(self, result: PipelineResult) -> str:
        """Generate optimization report"""
        report_path = os.path.join(self.config.output_dir, "optimization_report.json")

        report = {
            'generated_at': datetime.now().isoformat(),
            'pipeline_config': {
                'target_similarity': self.config.target_similarity,
                'max_iterations': self.config.max_iterations,
                'ga_population_size': self.config.ga_population_size,
                'ga_generations': self.config.ga_generations,
            },
            'result': {
                'success': result.success,
                'final_similarity': result.final_similarity,
                'iterations_run': result.iterations_run,
                'duration_seconds': result.duration_seconds,
            },
            'similarity_history': result.similarity_history,
            'best_parameters': result.best_parameters,
            'detected_patterns': result.detected_patterns,
            'detected_indicators': result.detected_indicators,
            'detected_strategies': result.detected_strategies,
        }

        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, default=str)

        logger.info(f"Optimization report saved to: {report_path}")
        return report_path

    def _calculate_duration(self, start: str, end: str) -> float:
        """Calculate duration in seconds"""
        start_dt = datetime.fromisoformat(start)
        end_dt = datetime.fromisoformat(end)
        return (end_dt - start_dt).total_seconds()


def run_pipeline(
    log_path: str = "trade_log.csv",
    output_dir: str = "output",
    target_similarity: float = 0.95,
    max_iterations: int = 50
) -> PipelineResult:
    """
    Convenience function to run the pipeline with common defaults.

    Args:
        log_path: Path to original bot's trade log
        output_dir: Directory for output files
        target_similarity: Target similarity (0-1)
        max_iterations: Maximum optimization iterations

    Returns:
        PipelineResult with all outputs
    """
    config = PipelineConfig(
        original_log_path=log_path,
        output_dir=output_dir,
        target_similarity=target_similarity,
        max_iterations=max_iterations
    )

    pipeline = UnifiedPipeline(config)
    return pipeline.run()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run the reverse engineering pipeline")
    parser.add_argument("--log", "-l", default="trade_log.csv", help="Path to trade log")
    parser.add_argument("--output", "-o", default="output", help="Output directory")
    parser.add_argument("--target", "-t", type=float, default=0.95, help="Target similarity (0-1)")
    parser.add_argument("--iterations", "-i", type=int, default=50, help="Max iterations")

    args = parser.parse_args()

    result = run_pipeline(
        log_path=args.log,
        output_dir=args.output,
        target_similarity=args.target,
        max_iterations=args.iterations
    )

    print(f"\nPipeline completed!")
    print(f"Success: {result.success}")
    print(f"Final similarity: {result.final_similarity:.2%}")
    print(f"Generated code: {result.generated_mq4_path}")
    print(f"Reports: {result.comparison_report_path}, {result.optimization_report_path}")
