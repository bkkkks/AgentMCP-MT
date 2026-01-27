#!/usr/bin/env python3
"""
MT4 Bot Reverse Engineer - Main Entry Point

This script runs the complete reverse engineering pipeline to extract
trading strategies from compiled MT4 bots.

Usage:
    python run_reverse_engineer.py --log trade_log.csv --target 0.95

Requirements:
    1. Run UltimateTradeLogger.mq4 alongside your original bot in MT4
    2. Export the trade log to CSV
    3. Run this script to reverse engineer the bot
"""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.unified_pipeline import UnifiedPipeline, PipelineConfig, run_pipeline


def print_banner():
    """Print welcome banner"""
    print("""
╔══════════════════════════════════════════════════════════════════════════════╗
║                    MT4 BOT REVERSE ENGINEERING SYSTEM                        ║
║                         Version 2.0 - Advanced ML                            ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  This system analyzes trading logs to extract and recreate trading           ║
║  strategies from compiled MT4 bots (EX4 files).                              ║
║                                                                              ║
║  Features:                                                                   ║
║    ✓ Reads ALL 700+ data points from UltimateTradeLogger                     ║
║    ✓ ML-based pattern detection (Decision Tree, Random Forest)               ║
║    ✓ Trade-by-trade comparison for accuracy measurement                      ║
║    ✓ Advanced MQ4 code generation (Grid, SMC, MTF, Trailing)                 ║
║    ✓ Genetic Algorithm optimization for parameter tuning                     ║
╚══════════════════════════════════════════════════════════════════════════════╝
    """)


def print_result(result):
    """Print pipeline result summary"""
    print("\n" + "=" * 80)
    print("                           PIPELINE RESULTS")
    print("=" * 80)

    status = "✓ SUCCESS" if result.success else "✗ INCOMPLETE"
    print(f"\n  Status: {status}")
    print(f"  Final Similarity: {result.final_similarity:.1%}")
    print(f"  Iterations Run: {result.iterations_run}")
    print(f"  Duration: {result.duration_seconds:.1f} seconds")

    if result.detected_indicators:
        print(f"\n  Detected Indicators:")
        for ind in result.detected_indicators:
            print(f"    - {ind}")

    if result.detected_strategies:
        print(f"\n  Detected Strategies:")
        for strat in result.detected_strategies:
            print(f"    - {strat}")

    if result.detected_patterns:
        print(f"\n  Top Entry Patterns:")
        for pattern in result.detected_patterns.get('entry_buy', [])[:3]:
            print(f"    BUY:  {pattern}")
        for pattern in result.detected_patterns.get('entry_sell', [])[:3]:
            print(f"    SELL: {pattern}")

    print(f"\n  Output Files:")
    if result.generated_mq4_path:
        print(f"    Generated MQ4: {result.generated_mq4_path}")
    if result.comparison_report_path:
        print(f"    Comparison Report: {result.comparison_report_path}")
    if result.optimization_report_path:
        print(f"    Optimization Report: {result.optimization_report_path}")

    print("\n" + "=" * 80)

    if result.success:
        print("""
  ✓ Target similarity reached!

  Next Steps:
  1. Review the generated MQ4 code in the output folder
  2. Compile it in MetaEditor
  3. Run backtest with same parameters as original bot
  4. Compare results using the trade comparator
        """)
    else:
        print("""
  ✗ Target similarity not reached.

  Recommendations:
  1. Collect more trading data (more trades = better patterns)
  2. Increase max iterations (--iterations 100)
  3. Check if bot uses strategies not yet detected
  4. Review the optimization report for insights
        """)


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(
        description="Reverse engineer MT4 trading bots from trade logs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  Basic usage:
    python run_reverse_engineer.py --log trade_log.csv

  With custom target:
    python run_reverse_engineer.py --log trade_log.csv --target 0.90

  Full options:
    python run_reverse_engineer.py --log trade_log.csv --output results --target 0.95 --iterations 100

For more information, see HOW_TO_RUN.md
        """
    )

    parser.add_argument(
        "--log", "-l",
        default="trade_log.csv",
        help="Path to the trade log CSV file from UltimateTradeLogger (default: trade_log.csv)"
    )

    parser.add_argument(
        "--output", "-o",
        default="output",
        help="Output directory for generated files (default: output)"
    )

    parser.add_argument(
        "--target", "-t",
        type=float,
        default=0.95,
        help="Target similarity score 0-1 (default: 0.95 = 95%%)"
    )

    parser.add_argument(
        "--iterations", "-i",
        type=int,
        default=50,
        help="Maximum optimization iterations (default: 50)"
    )

    parser.add_argument(
        "--name", "-n",
        default="GeneratedBot",
        help="Name for the generated bot (default: GeneratedBot)"
    )

    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="Suppress detailed output"
    )

    args = parser.parse_args()

    # Print banner
    if not args.quiet:
        print_banner()

    # Check if log file exists
    if not os.path.exists(args.log):
        print(f"\n  ERROR: Trade log file not found: {args.log}")
        print("""
  To get started:
  1. Run UltimateTradeLogger.mq4 in MT4 alongside your original bot
  2. Let it collect trading data
  3. Export the log to CSV
  4. Run this script with --log <path_to_log.csv>

  Or use the test data:
    python run_reverse_engineer.py --log test_data/sample_log.csv
        """)
        sys.exit(1)

    # Create config
    config = PipelineConfig(
        original_log_path=args.log,
        output_dir=args.output,
        generated_bot_name=args.name,
        target_similarity=args.target,
        max_iterations=args.iterations
    )

    # Run pipeline
    print(f"\n  Starting reverse engineering pipeline...")
    print(f"  Log file: {args.log}")
    print(f"  Target similarity: {args.target:.0%}")
    print(f"  Max iterations: {args.iterations}")
    print()

    pipeline = UnifiedPipeline(config)
    result = pipeline.run()

    # Print results
    if not args.quiet:
        print_result(result)

    # Return exit code
    sys.exit(0 if result.success else 1)


if __name__ == "__main__":
    main()
