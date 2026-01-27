"""
Genetic Algorithm Optimizer
يحسّن Parameters للوصول لأقصى تشابه مع البوت الأصلي
"""

import json
import random
import copy
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Callable
from dataclasses import dataclass, field
from datetime import datetime
from abc import ABC, abstractmethod

import numpy as np
from loguru import logger


# ============================================
# Data Classes
# ============================================

@dataclass
class Parameter:
    """معامل واحد"""
    name: str
    min_value: float
    max_value: float
    step: float = 1.0
    current_value: float = 0.0
    is_integer: bool = False

    def __post_init__(self):
        if self.current_value == 0:
            self.current_value = (self.min_value + self.max_value) / 2

    def random_value(self) -> float:
        """قيمة عشوائية"""
        steps = int((self.max_value - self.min_value) / self.step)
        random_step = random.randint(0, steps)
        value = self.min_value + (random_step * self.step)
        return int(value) if self.is_integer else value

    def mutate(self, mutation_rate: float = 0.1) -> float:
        """طفرة"""
        if random.random() > mutation_rate:
            return self.current_value

        # Random change within 20% of range
        range_size = self.max_value - self.min_value
        change = random.uniform(-0.2, 0.2) * range_size
        new_value = self.current_value + change

        # Clip to bounds
        new_value = max(self.min_value, min(self.max_value, new_value))

        # Round to step
        steps = round((new_value - self.min_value) / self.step)
        new_value = self.min_value + (steps * self.step)

        return int(new_value) if self.is_integer else new_value


@dataclass
class Individual:
    """فرد في المجتمع (مجموعة parameters)"""
    parameters: Dict[str, float]
    fitness: float = 0.0
    generation: int = 0

    def to_dict(self) -> Dict:
        return {
            'parameters': self.parameters,
            'fitness': self.fitness,
            'generation': self.generation
        }


@dataclass
class OptimizationResult:
    """نتيجة التحسين"""
    best_individual: Individual
    best_fitness: float
    generations_run: int
    fitness_history: List[float]
    population_diversity: List[float]
    time_taken_seconds: float
    parameters_tested: int

    def to_dict(self) -> Dict:
        return {
            'best_parameters': self.best_individual.parameters,
            'best_fitness': self.best_fitness,
            'generations_run': self.generations_run,
            'fitness_history': self.fitness_history,
            'time_taken_seconds': self.time_taken_seconds,
            'parameters_tested': self.parameters_tested,
        }


# ============================================
# Default Parameters for Trading Bot
# ============================================

DEFAULT_PARAMETERS = [
    # Entry
    Parameter("RSI_Period", 5, 21, 1, 14, True),
    Parameter("RSI_BuyLevel", 20, 40, 1, 30),
    Parameter("RSI_SellLevel", 60, 80, 1, 70),
    Parameter("MACD_Fast", 8, 20, 1, 12, True),
    Parameter("MACD_Slow", 20, 40, 1, 26, True),
    Parameter("MACD_Signal", 5, 15, 1, 9, True),
    Parameter("Stoch_K", 5, 21, 1, 14, True),
    Parameter("Stoch_D", 2, 5, 1, 3, True),
    Parameter("BB_Period", 10, 30, 1, 20, True),
    Parameter("BB_Deviation", 1.5, 3.0, 0.1, 2.0),
    Parameter("ADX_Period", 10, 20, 1, 14, True),
    Parameter("ADX_Threshold", 15, 35, 1, 25),
    Parameter("MinEntryScore", 1, 5, 1, 2, True),

    # SL
    Parameter("SL_FixedPips", 20, 100, 5, 50),
    Parameter("SL_ATR_Multiplier", 1.0, 4.0, 0.5, 2.0),
    Parameter("SL_ATR_Period", 7, 21, 1, 14, True),
    Parameter("SL_SwingLookback", 10, 50, 5, 20, True),

    # Breakeven
    Parameter("BreakevenPips", 10, 50, 5, 20),
    Parameter("BreakevenLock", 0, 20, 5, 5),

    # Trailing
    Parameter("TrailPips", 10, 50, 5, 20),
    Parameter("TrailStep", 5, 20, 5, 10),
    Parameter("TrailATR_Mult", 0.5, 3.0, 0.5, 1.5),
    Parameter("TrailActivation", 10, 50, 5, 30),

    # TP
    Parameter("TP_FixedPips", 30, 200, 10, 100),
    Parameter("TP_RiskReward", 1.0, 4.0, 0.5, 2.0),

    # Partial Close
    Parameter("PartialClose1_Percent", 20, 70, 10, 50),
    Parameter("PartialClose1_Pips", 20, 80, 10, 40),
    Parameter("PartialClose2_Percent", 10, 50, 10, 30),
    Parameter("PartialClose2_Pips", 40, 120, 10, 70),

    # Grid
    Parameter("GridStepPips", 10, 50, 5, 20),
    Parameter("MaxGridLevels", 1, 10, 1, 5, True),
    Parameter("GridLotMultiplier", 1.0, 3.0, 0.5, 1.5),
]


# ============================================
# Fitness Function Interface
# ============================================

class FitnessFunction(ABC):
    """واجهة دالة اللياقة"""

    @abstractmethod
    def evaluate(self, parameters: Dict[str, float]) -> float:
        """
        تقييم مجموعة معاملات
        Returns: fitness score (0-100)
        """
        pass


class TradeSimilarityFitness(FitnessFunction):
    """
    تقييم بناءً على تشابه الصفقات
    """

    def __init__(self,
                 original_trades: List[Dict],
                 trade_comparator: Any = None):
        self.original_trades = original_trades
        self.trade_comparator = trade_comparator

    def evaluate(self, parameters: Dict[str, float]) -> float:
        """
        تقييم التشابه مع الصفقات الأصلية
        """
        # This would normally:
        # 1. Generate code with these parameters
        # 2. Run backtest
        # 3. Compare trades
        # 4. Return similarity score

        # Simplified simulation for now
        score = 0.0

        # Check RSI alignment
        rsi_buy = parameters.get('RSI_BuyLevel', 30)
        if 25 <= rsi_buy <= 35:
            score += 10

        rsi_sell = parameters.get('RSI_SellLevel', 70)
        if 65 <= rsi_sell <= 75:
            score += 10

        # Check SL/TP ratio
        sl_pips = parameters.get('SL_FixedPips', 50)
        tp_pips = parameters.get('TP_FixedPips', 100)
        rr_ratio = tp_pips / sl_pips if sl_pips > 0 else 1

        if 1.5 <= rr_ratio <= 3.0:
            score += 15
        elif 1.0 <= rr_ratio <= 4.0:
            score += 10

        # Check trailing
        trail_pips = parameters.get('TrailPips', 20)
        if 15 <= trail_pips <= 30:
            score += 10

        # Check breakeven
        be_pips = parameters.get('BreakevenPips', 20)
        if 15 <= be_pips <= 30:
            score += 10

        # Add randomness to simulate real evaluation
        score += random.uniform(-5, 5)

        # Normalize to 0-100
        score = min(100, max(0, score * 2))

        return score


# ============================================
# Genetic Algorithm
# ============================================

class GeneticOptimizer:
    """
    Genetic Algorithm Optimizer
    """

    def __init__(self,
                 parameters: List[Parameter],
                 fitness_function: FitnessFunction,
                 population_size: int = 50,
                 elite_size: int = 5,
                 mutation_rate: float = 0.1,
                 crossover_rate: float = 0.7):
        """
        Args:
            parameters: قائمة المعاملات للتحسين
            fitness_function: دالة اللياقة
            population_size: حجم المجتمع
            elite_size: عدد النخبة
            mutation_rate: معدل الطفرة
            crossover_rate: معدل التهجين
        """
        self.parameters = {p.name: p for p in parameters}
        self.fitness_function = fitness_function
        self.population_size = population_size
        self.elite_size = elite_size
        self.mutation_rate = mutation_rate
        self.crossover_rate = crossover_rate

        self.population: List[Individual] = []
        self.best_individual: Optional[Individual] = None
        self.generation = 0

        self.fitness_history: List[float] = []
        self.diversity_history: List[float] = []

        logger.info(f"GeneticOptimizer initialized")
        logger.info(f"   Parameters: {len(parameters)}")
        logger.info(f"   Population: {population_size}")
        logger.info(f"   Mutation rate: {mutation_rate}")

    def initialize_population(self):
        """تهيئة المجتمع الأولي"""
        self.population = []

        for i in range(self.population_size):
            params = {}
            for name, param in self.parameters.items():
                params[name] = param.random_value()

            individual = Individual(parameters=params, generation=0)
            self.population.append(individual)

        logger.info(f"Initialized population with {len(self.population)} individuals")

    def evaluate_population(self):
        """تقييم كل أفراد المجتمع"""
        for individual in self.population:
            if individual.fitness == 0:
                individual.fitness = self.fitness_function.evaluate(individual.parameters)

        # Sort by fitness (descending)
        self.population.sort(key=lambda x: x.fitness, reverse=True)

        # Update best
        if self.best_individual is None or self.population[0].fitness > self.best_individual.fitness:
            self.best_individual = copy.deepcopy(self.population[0])

        # Record history
        self.fitness_history.append(self.population[0].fitness)
        self.diversity_history.append(self._calculate_diversity())

    def _calculate_diversity(self) -> float:
        """حساب تنوع المجتمع"""
        if len(self.population) < 2:
            return 0.0

        # Calculate variance of each parameter
        variances = []
        for param_name in self.parameters:
            values = [ind.parameters[param_name] for ind in self.population]
            variances.append(np.var(values))

        return np.mean(variances)

    def select_parents(self) -> Tuple[Individual, Individual]:
        """اختيار الآباء (Tournament Selection)"""
        tournament_size = 3

        def tournament():
            candidates = random.sample(self.population, tournament_size)
            return max(candidates, key=lambda x: x.fitness)

        return tournament(), tournament()

    def crossover(self, parent1: Individual, parent2: Individual) -> Tuple[Individual, Individual]:
        """التهجين"""
        if random.random() > self.crossover_rate:
            return copy.deepcopy(parent1), copy.deepcopy(parent2)

        child1_params = {}
        child2_params = {}

        for param_name in self.parameters:
            if random.random() < 0.5:
                child1_params[param_name] = parent1.parameters[param_name]
                child2_params[param_name] = parent2.parameters[param_name]
            else:
                child1_params[param_name] = parent2.parameters[param_name]
                child2_params[param_name] = parent1.parameters[param_name]

        child1 = Individual(parameters=child1_params, generation=self.generation + 1)
        child2 = Individual(parameters=child2_params, generation=self.generation + 1)

        return child1, child2

    def mutate(self, individual: Individual) -> Individual:
        """الطفرة"""
        new_params = {}

        for param_name, param in self.parameters.items():
            param.current_value = individual.parameters[param_name]
            new_params[param_name] = param.mutate(self.mutation_rate)

        return Individual(parameters=new_params, generation=individual.generation)

    def evolve(self):
        """تطور جيل واحد"""
        # Keep elite
        new_population = copy.deepcopy(self.population[:self.elite_size])

        # Create rest through selection, crossover, mutation
        while len(new_population) < self.population_size:
            parent1, parent2 = self.select_parents()
            child1, child2 = self.crossover(parent1, parent2)

            child1 = self.mutate(child1)
            child2 = self.mutate(child2)

            new_population.append(child1)
            if len(new_population) < self.population_size:
                new_population.append(child2)

        self.population = new_population
        self.generation += 1

    def run(self,
            max_generations: int = 100,
            target_fitness: float = 95.0,
            stagnation_limit: int = 20,
            callback: Optional[Callable[[int, Individual], None]] = None) -> OptimizationResult:
        """
        تشغيل التحسين

        Args:
            max_generations: الحد الأقصى للأجيال
            target_fitness: هدف اللياقة
            stagnation_limit: حد الركود (التوقف إذا لم يتحسن)
            callback: دالة تُستدعى بعد كل جيل
        """
        start_time = datetime.now()

        logger.info(f"🧬 Starting Genetic Algorithm Optimization")
        logger.info(f"   Max generations: {max_generations}")
        logger.info(f"   Target fitness: {target_fitness}")

        # Initialize
        self.initialize_population()
        self.evaluate_population()

        stagnation_counter = 0
        last_best_fitness = 0

        for gen in range(max_generations):
            # Evolve
            self.evolve()
            self.evaluate_population()

            current_best = self.population[0].fitness

            # Check improvement
            if current_best > last_best_fitness:
                stagnation_counter = 0
                last_best_fitness = current_best
            else:
                stagnation_counter += 1

            # Log progress
            if gen % 10 == 0:
                logger.info(
                    f"   Generation {gen}: Best={current_best:.2f}, "
                    f"Avg={np.mean([i.fitness for i in self.population]):.2f}, "
                    f"Diversity={self.diversity_history[-1]:.4f}"
                )

            # Callback
            if callback:
                callback(gen, self.best_individual)

            # Check termination conditions
            if current_best >= target_fitness:
                logger.info(f"✅ Target fitness reached at generation {gen}")
                break

            if stagnation_counter >= stagnation_limit:
                logger.info(f"⏹️ Stagnation limit reached at generation {gen}")
                break

        end_time = datetime.now()
        time_taken = (end_time - start_time).total_seconds()

        result = OptimizationResult(
            best_individual=self.best_individual,
            best_fitness=self.best_individual.fitness,
            generations_run=self.generation,
            fitness_history=self.fitness_history,
            population_diversity=self.diversity_history,
            time_taken_seconds=time_taken,
            parameters_tested=self.generation * self.population_size,
        )

        logger.info(f"🏁 Optimization complete!")
        logger.info(f"   Best fitness: {result.best_fitness:.2f}")
        logger.info(f"   Generations: {result.generations_run}")
        logger.info(f"   Time: {time_taken:.1f}s")

        return result

    def save_result(self, result: OptimizationResult, filepath: str):
        """حفظ النتيجة"""
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, 'w', encoding='utf-8') as f:
            json.dump(result.to_dict(), f, ensure_ascii=False, indent=2)

        logger.info(f"💾 Result saved to {filepath}")


# ============================================
# Utility Functions
# ============================================

def optimize_for_similarity(original_log_path: str,
                           max_generations: int = 50,
                           target_similarity: float = 90.0) -> OptimizationResult:
    """
    تحسين للوصول لأقصى تشابه

    Args:
        original_log_path: مسار لوج البوت الأصلي
        max_generations: الحد الأقصى للأجيال
        target_similarity: النسبة المستهدفة
    """
    # Load original trades (simplified)
    original_trades = []  # Would load from log

    # Create fitness function
    fitness_fn = TradeSimilarityFitness(original_trades)

    # Create optimizer
    optimizer = GeneticOptimizer(
        parameters=DEFAULT_PARAMETERS,
        fitness_function=fitness_fn,
        population_size=50,
        mutation_rate=0.15
    )

    # Run
    result = optimizer.run(
        max_generations=max_generations,
        target_fitness=target_similarity,
        stagnation_limit=15
    )

    return result


# ============================================
# Test
# ============================================

if __name__ == "__main__":
    print("🧬 Genetic Algorithm Optimizer Test\n")

    # Create simple fitness function for testing
    class TestFitness(FitnessFunction):
        def evaluate(self, parameters: Dict[str, float]) -> float:
            # Target: RSI_BuyLevel=28, RSI_SellLevel=72
            score = 0

            rsi_buy = parameters.get('RSI_BuyLevel', 30)
            score += max(0, 20 - abs(rsi_buy - 28))

            rsi_sell = parameters.get('RSI_SellLevel', 70)
            score += max(0, 20 - abs(rsi_sell - 72))

            sl = parameters.get('SL_FixedPips', 50)
            score += max(0, 20 - abs(sl - 45))

            tp = parameters.get('TP_FixedPips', 100)
            score += max(0, 20 - abs(tp - 90))

            return min(100, score)

    fitness_fn = TestFitness()

    optimizer = GeneticOptimizer(
        parameters=DEFAULT_PARAMETERS,
        fitness_function=fitness_fn,
        population_size=30,
        mutation_rate=0.2
    )

    result = optimizer.run(
        max_generations=30,
        target_fitness=90
    )

    print(f"\n📊 Results:")
    print(f"   Best fitness: {result.best_fitness:.2f}")
    print(f"   Generations: {result.generations_run}")
    print(f"   Time: {result.time_taken_seconds:.1f}s")

    print(f"\n🎯 Best Parameters:")
    for name, value in result.best_individual.parameters.items():
        print(f"   {name}: {value}")

    # Save
    optimizer.save_result(result, "./output/optimization_result.json")
