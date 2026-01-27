"""
ML Pattern Detector - يكتشف الأنماط باستخدام Machine Learning
يستخدم Decision Tree لاستخراج القواعد الفعلية
"""

import json
import pickle
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np
import pandas as pd
from loguru import logger

# ML Libraries
from sklearn.tree import DecisionTreeClassifier, export_text
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.preprocessing import StandardScaler
from sklearn.feature_selection import SelectKBest, f_classif, mutual_info_classif

from comprehensive_log_analyzer import ComprehensiveLogAnalyzer, COLUMN_CATEGORIES


# ============================================
# Data Classes
# ============================================

@dataclass
class ExtractedRule:
    """قاعدة مُستخرجة من Decision Tree"""
    condition: str              # الشرط النصي (مثل "RSI_14_H1 < 30")
    mq4_code: str              # الكود بصيغة MQ4
    indicator: str             # اسم المؤشر
    operator: str              # العملية (< , >, ==, etc.)
    threshold: float           # القيمة الحدية
    confidence: float          # نسبة الثقة (0-1)
    samples: int               # عدد العينات
    importance: float          # أهمية الميزة

@dataclass
class DetectedPattern:
    """نمط مُكتشف"""
    name: str                           # اسم النمط
    pattern_type: str                   # نوع (entry_buy, entry_sell, modify_sl, etc.)
    rules: List[ExtractedRule]          # القواعد
    combined_condition: str             # الشرط المُجمّع
    mq4_code: str                       # كود MQ4 كامل
    confidence: float                   # الثقة الإجمالية
    accuracy: float                     # دقة التنبؤ
    samples_matched: int                # عدد العينات المُطابقة

@dataclass
class MLAnalysisResult:
    """نتيجة التحليل"""
    entry_buy_patterns: List[DetectedPattern]
    entry_sell_patterns: List[DetectedPattern]
    sl_modification_patterns: List[DetectedPattern]
    tp_modification_patterns: List[DetectedPattern]
    exit_patterns: List[DetectedPattern]

    # Statistics
    total_trades_analyzed: int
    feature_importance: Dict[str, float]
    best_indicators: List[str]
    model_accuracy: Dict[str, float]
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict:
        return {
            'entry_buy_patterns': [self._pattern_to_dict(p) for p in self.entry_buy_patterns],
            'entry_sell_patterns': [self._pattern_to_dict(p) for p in self.entry_sell_patterns],
            'sl_modification_patterns': [self._pattern_to_dict(p) for p in self.sl_modification_patterns],
            'tp_modification_patterns': [self._pattern_to_dict(p) for p in self.tp_modification_patterns],
            'exit_patterns': [self._pattern_to_dict(p) for p in self.exit_patterns],
            'total_trades_analyzed': self.total_trades_analyzed,
            'feature_importance': self.feature_importance,
            'best_indicators': self.best_indicators,
            'model_accuracy': self.model_accuracy,
            'timestamp': self.timestamp.isoformat(),
        }

    def _pattern_to_dict(self, pattern: DetectedPattern) -> Dict:
        return {
            'name': pattern.name,
            'pattern_type': pattern.pattern_type,
            'rules': [
                {
                    'condition': r.condition,
                    'mq4_code': r.mq4_code,
                    'indicator': r.indicator,
                    'operator': r.operator,
                    'threshold': r.threshold,
                    'confidence': r.confidence,
                    'importance': r.importance,
                }
                for r in pattern.rules
            ],
            'combined_condition': pattern.combined_condition,
            'mq4_code': pattern.mq4_code,
            'confidence': pattern.confidence,
            'accuracy': pattern.accuracy,
            'samples_matched': pattern.samples_matched,
        }


# ============================================
# Indicator to MQ4 Mapping
# ============================================

INDICATOR_TO_MQ4 = {
    # RSI
    'RSI_5': 'iRSI(NULL, {tf}, 5, PRICE_CLOSE, 0)',
    'RSI_7': 'iRSI(NULL, {tf}, 7, PRICE_CLOSE, 0)',
    'RSI_14': 'iRSI(NULL, {tf}, 14, PRICE_CLOSE, 0)',
    'RSI_21': 'iRSI(NULL, {tf}, 21, PRICE_CLOSE, 0)',

    # MACD
    'MACD_Main': 'iMACD(NULL, {tf}, 12, 26, 9, PRICE_CLOSE, MODE_MAIN, 0)',
    'MACD_Signal': 'iMACD(NULL, {tf}, 12, 26, 9, PRICE_CLOSE, MODE_SIGNAL, 0)',
    'MACD_Hist': 'iMACD(NULL, {tf}, 12, 26, 9, PRICE_CLOSE, MODE_MAIN, 0) - iMACD(NULL, {tf}, 12, 26, 9, PRICE_CLOSE, MODE_SIGNAL, 0)',

    # Stochastic
    'Stoch_K': 'iStochastic(NULL, {tf}, 14, 3, 3, MODE_SMA, 0, MODE_MAIN, 0)',
    'Stoch_D': 'iStochastic(NULL, {tf}, 14, 3, 3, MODE_SMA, 0, MODE_SIGNAL, 0)',

    # Bollinger
    'BB_Upper': 'iBands(NULL, {tf}, 20, 2, 0, PRICE_CLOSE, MODE_UPPER, 0)',
    'BB_Middle': 'iBands(NULL, {tf}, 20, 2, 0, PRICE_CLOSE, MODE_MAIN, 0)',
    'BB_Lower': 'iBands(NULL, {tf}, 20, 2, 0, PRICE_CLOSE, MODE_LOWER, 0)',
    'BB_Percent': '(Close - iBands(NULL, {tf}, 20, 2, 0, PRICE_CLOSE, MODE_LOWER, 0)) / (iBands(NULL, {tf}, 20, 2, 0, PRICE_CLOSE, MODE_UPPER, 0) - iBands(NULL, {tf}, 20, 2, 0, PRICE_CLOSE, MODE_LOWER, 0))',

    # ATR
    'ATR_7': 'iATR(NULL, {tf}, 7, 0)',
    'ATR_14': 'iATR(NULL, {tf}, 14, 0)',
    'ATR_21': 'iATR(NULL, {tf}, 21, 0)',

    # ADX
    'ADX': 'iADX(NULL, {tf}, 14, PRICE_CLOSE, MODE_MAIN, 0)',
    'ADX_PlusDI': 'iADX(NULL, {tf}, 14, PRICE_CLOSE, MODE_PLUSDI, 0)',
    'ADX_MinusDI': 'iADX(NULL, {tf}, 14, PRICE_CLOSE, MODE_MINUSDI, 0)',

    # CCI
    'CCI_14': 'iCCI(NULL, {tf}, 14, PRICE_TYPICAL, 0)',
    'CCI_20': 'iCCI(NULL, {tf}, 20, PRICE_TYPICAL, 0)',

    # Williams %R
    'WPR_14': 'iWPR(NULL, {tf}, 14, 0)',

    # Momentum
    'Momentum_10': 'iMomentum(NULL, {tf}, 10, PRICE_CLOSE, 0)',

    # Moving Averages
    'SMA_5': 'iMA(NULL, {tf}, 5, 0, MODE_SMA, PRICE_CLOSE, 0)',
    'SMA_10': 'iMA(NULL, {tf}, 10, 0, MODE_SMA, PRICE_CLOSE, 0)',
    'SMA_20': 'iMA(NULL, {tf}, 20, 0, MODE_SMA, PRICE_CLOSE, 0)',
    'SMA_50': 'iMA(NULL, {tf}, 50, 0, MODE_SMA, PRICE_CLOSE, 0)',
    'SMA_100': 'iMA(NULL, {tf}, 100, 0, MODE_SMA, PRICE_CLOSE, 0)',
    'SMA_200': 'iMA(NULL, {tf}, 200, 0, MODE_SMA, PRICE_CLOSE, 0)',
    'EMA_5': 'iMA(NULL, {tf}, 5, 0, MODE_EMA, PRICE_CLOSE, 0)',
    'EMA_10': 'iMA(NULL, {tf}, 10, 0, MODE_EMA, PRICE_CLOSE, 0)',
    'EMA_20': 'iMA(NULL, {tf}, 20, 0, MODE_EMA, PRICE_CLOSE, 0)',
    'EMA_50': 'iMA(NULL, {tf}, 50, 0, MODE_EMA, PRICE_CLOSE, 0)',
    'EMA_100': 'iMA(NULL, {tf}, 100, 0, MODE_EMA, PRICE_CLOSE, 0)',
    'EMA_200': 'iMA(NULL, {tf}, 200, 0, MODE_EMA, PRICE_CLOSE, 0)',

    # Parabolic SAR
    'SAR': 'iSAR(NULL, {tf}, 0.02, 0.2, 0)',

    # Ichimoku
    'Ichimoku_Tenkan': 'iIchimoku(NULL, {tf}, 9, 26, 52, MODE_TENKANSEN, 0)',
    'Ichimoku_Kijun': 'iIchimoku(NULL, {tf}, 9, 26, 52, MODE_KIJUNSEN, 0)',
    'Ichimoku_SpanA': 'iIchimoku(NULL, {tf}, 9, 26, 52, MODE_SENKOUSPANA, 0)',
    'Ichimoku_SpanB': 'iIchimoku(NULL, {tf}, 9, 26, 52, MODE_SENKOUSPANB, 0)',

    # Bill Williams
    'AC': 'iAC(NULL, {tf}, 0)',
    'AO': 'iAO(NULL, {tf}, 0)',
    'Alligator_Jaw': 'iAlligator(NULL, {tf}, 13, 8, 8, 5, 5, 3, MODE_SMA, PRICE_MEDIAN, MODE_GATORJAW, 0)',
    'Alligator_Teeth': 'iAlligator(NULL, {tf}, 13, 8, 8, 5, 5, 3, MODE_SMA, PRICE_MEDIAN, MODE_GATORTEETH, 0)',
    'Alligator_Lips': 'iAlligator(NULL, {tf}, 13, 8, 8, 5, 5, 3, MODE_SMA, PRICE_MEDIAN, MODE_GATORLIPS, 0)',
    'BearsPower': 'iBearsPower(NULL, {tf}, 13, PRICE_CLOSE, 0)',
    'BullsPower': 'iBullsPower(NULL, {tf}, 13, PRICE_CLOSE, 0)',
    'DeMarker': 'iDeMarker(NULL, {tf}, 14, 0)',
    'RVI_Main': 'iRVI(NULL, {tf}, 10, MODE_MAIN, 0)',
    'RVI_Signal': 'iRVI(NULL, {tf}, 10, MODE_SIGNAL, 0)',
}

TIMEFRAME_MAP = {
    'M1': 'PERIOD_M1',
    'M5': 'PERIOD_M5',
    'M15': 'PERIOD_M15',
    'M30': 'PERIOD_M30',
    'H1': 'PERIOD_H1',
    'H4': 'PERIOD_H4',
    'D1': 'PERIOD_D1',
    'W1': 'PERIOD_W1',
    'MN': 'PERIOD_MN1',
}


# ============================================
# ML Pattern Detector
# ============================================

class MLPatternDetector:
    """
    يكتشف الأنماط باستخدام Machine Learning
    """

    def __init__(self,
                 max_depth: int = 5,
                 min_samples_leaf: int = 10,
                 n_top_features: int = 20):
        """
        Args:
            max_depth: عمق الشجرة (أقل = قواعد أبسط)
            min_samples_leaf: الحد الأدنى للعينات في الورقة
            n_top_features: عدد أفضل الميزات للاستخدام
        """
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.n_top_features = n_top_features

        # Models
        self.models: Dict[str, DecisionTreeClassifier] = {}
        self.scalers: Dict[str, StandardScaler] = {}
        self.feature_names: Dict[str, List[str]] = {}
        self.feature_importance: Dict[str, Dict[str, float]] = {}

        # Results
        self.result: Optional[MLAnalysisResult] = None

        logger.info(f"MLPatternDetector initialized (max_depth={max_depth})")

    def analyze(self, analyzer: ComprehensiveLogAnalyzer) -> MLAnalysisResult:
        """
        تحليل البيانات واستخراج الأنماط

        Args:
            analyzer: محلل اللوج المُحمّل بالبيانات
        """
        logger.info("🔍 Starting ML Pattern Detection...")

        # 1. Entry patterns (BUY/SELL)
        entry_buy_patterns = self._detect_entry_patterns(analyzer, 'BUY')
        entry_sell_patterns = self._detect_entry_patterns(analyzer, 'SELL')

        # 2. SL modification patterns
        sl_patterns = self._detect_sl_patterns(analyzer)

        # 3. TP modification patterns
        tp_patterns = self._detect_tp_patterns(analyzer)

        # 4. Exit patterns (optional)
        exit_patterns = []  # TODO: Implement if needed

        # 5. Calculate overall feature importance
        combined_importance = self._get_combined_feature_importance()

        # 6. Get best indicators
        best_indicators = sorted(combined_importance.items(), key=lambda x: x[1], reverse=True)[:20]
        best_indicators = [ind for ind, _ in best_indicators]

        # 7. Model accuracies
        model_accuracy = {}
        for name, model in self.models.items():
            if hasattr(model, 'accuracy_'):
                model_accuracy[name] = model.accuracy_

        self.result = MLAnalysisResult(
            entry_buy_patterns=entry_buy_patterns,
            entry_sell_patterns=entry_sell_patterns,
            sl_modification_patterns=sl_patterns,
            tp_modification_patterns=tp_patterns,
            exit_patterns=exit_patterns,
            total_trades_analyzed=len(analyzer.get_entries()) if analyzer.df is not None else 0,
            feature_importance=combined_importance,
            best_indicators=best_indicators,
            model_accuracy=model_accuracy,
        )

        logger.info(f"✅ Analysis complete!")
        logger.info(f"   BUY patterns: {len(entry_buy_patterns)}")
        logger.info(f"   SELL patterns: {len(entry_sell_patterns)}")
        logger.info(f"   SL patterns: {len(sl_patterns)}")
        logger.info(f"   TP patterns: {len(tp_patterns)}")

        return self.result

    def _detect_entry_patterns(self, analyzer: ComprehensiveLogAnalyzer, trade_type: str) -> List[DetectedPattern]:
        """اكتشاف أنماط الدخول"""
        logger.info(f"📊 Detecting {trade_type} entry patterns...")

        # Get data
        if trade_type == 'BUY':
            entries = analyzer.get_buy_entries()
        else:
            entries = analyzer.get_sell_entries()

        if len(entries) < self.min_samples_leaf:
            logger.warning(f"Not enough {trade_type} entries ({len(entries)})")
            return []

        # Get all entries for comparison
        all_entries = analyzer.get_entries()

        # Create labels: 1 = this trade type, 0 = other
        y = (all_entries['TradeType'] == trade_type).astype(int)

        # Get features
        X, _ = analyzer.get_features_for_ml('OPEN')

        if X.empty:
            logger.warning("No features available")
            return []

        # Select best features
        X_selected, selected_features = self._select_features(X, y)

        # Train Decision Tree
        model = self._train_decision_tree(X_selected, y, f'entry_{trade_type.lower()}')

        if model is None:
            return []

        # Extract rules
        rules = self._extract_rules_from_tree(model, selected_features)

        if not rules:
            return []

        # Create pattern
        pattern = self._create_pattern(
            name=f'{trade_type}_Entry_Strategy',
            pattern_type=f'entry_{trade_type.lower()}',
            rules=rules,
            model=model,
            X=X_selected,
            y=y
        )

        return [pattern] if pattern else []

    def _detect_sl_patterns(self, analyzer: ComprehensiveLogAnalyzer) -> List[DetectedPattern]:
        """اكتشاف أنماط تغيير SL"""
        logger.info("📊 Detecting SL modification patterns...")

        modifications = analyzer.get_sl_modifications()

        if len(modifications) < self.min_samples_leaf:
            logger.warning(f"Not enough SL modifications ({len(modifications)})")
            return []

        # Get features
        X, y = analyzer.get_features_for_ml('MODIFY_SL')

        if X.empty or len(y.unique()) < 2:
            logger.warning("Not enough data for SL pattern detection")
            return []

        # Select features
        X_selected, selected_features = self._select_features(X, y)

        # Train
        model = self._train_decision_tree(X_selected, y, 'sl_modification')

        if model is None:
            return []

        # Extract rules
        rules = self._extract_rules_from_tree(model, selected_features)

        if not rules:
            return []

        # Detect specific SL patterns
        patterns = []

        # Pattern 1: Trailing Stop
        trailing_pattern = self._detect_trailing_stop_pattern(analyzer)
        if trailing_pattern:
            patterns.append(trailing_pattern)

        # Pattern 2: Breakeven
        breakeven_pattern = self._detect_breakeven_pattern(analyzer)
        if breakeven_pattern:
            patterns.append(breakeven_pattern)

        # Pattern 3: ATR-based
        atr_pattern = self._detect_atr_sl_pattern(analyzer, rules)
        if atr_pattern:
            patterns.append(atr_pattern)

        # General ML pattern
        general_pattern = self._create_pattern(
            name='SL_Modification_Strategy',
            pattern_type='modify_sl',
            rules=rules,
            model=model,
            X=X_selected,
            y=y
        )
        if general_pattern:
            patterns.append(general_pattern)

        return patterns

    def _detect_tp_patterns(self, analyzer: ComprehensiveLogAnalyzer) -> List[DetectedPattern]:
        """اكتشاف أنماط تغيير TP"""
        logger.info("📊 Detecting TP modification patterns...")

        modifications = analyzer.get_tp_modifications()

        if len(modifications) < self.min_samples_leaf:
            logger.warning(f"Not enough TP modifications ({len(modifications)})")
            return []

        X, y = analyzer.get_features_for_ml('MODIFY_TP')

        if X.empty or len(y.unique()) < 2:
            return []

        X_selected, selected_features = self._select_features(X, y)
        model = self._train_decision_tree(X_selected, y, 'tp_modification')

        if model is None:
            return []

        rules = self._extract_rules_from_tree(model, selected_features)

        if not rules:
            return []

        pattern = self._create_pattern(
            name='TP_Modification_Strategy',
            pattern_type='modify_tp',
            rules=rules,
            model=model,
            X=X_selected,
            y=y
        )

        return [pattern] if pattern else []

    def _select_features(self, X: pd.DataFrame, y: pd.Series) -> Tuple[pd.DataFrame, List[str]]:
        """اختيار أفضل الميزات"""
        if len(X.columns) <= self.n_top_features:
            return X, list(X.columns)

        # Remove constant columns
        non_constant = X.columns[X.nunique() > 1]
        X = X[non_constant]

        # Use mutual information for feature selection
        try:
            selector = SelectKBest(score_func=mutual_info_classif, k=min(self.n_top_features, len(X.columns)))
            selector.fit(X, y)

            selected_mask = selector.get_support()
            selected_features = X.columns[selected_mask].tolist()

            return X[selected_features], selected_features

        except Exception as e:
            logger.warning(f"Feature selection failed: {e}")
            return X.iloc[:, :self.n_top_features], list(X.columns[:self.n_top_features])

    def _train_decision_tree(self, X: pd.DataFrame, y: pd.Series, name: str) -> Optional[DecisionTreeClassifier]:
        """تدريب Decision Tree"""
        try:
            # Split data
            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

            # Train
            model = DecisionTreeClassifier(
                max_depth=self.max_depth,
                min_samples_leaf=self.min_samples_leaf,
                random_state=42
            )
            model.fit(X_train, y_train)

            # Evaluate
            y_pred = model.predict(X_test)
            accuracy = accuracy_score(y_test, y_pred)
            model.accuracy_ = accuracy

            # Store
            self.models[name] = model
            self.feature_names[name] = list(X.columns)
            self.feature_importance[name] = dict(zip(X.columns, model.feature_importances_))

            logger.info(f"   Trained {name}: accuracy={accuracy:.2%}")

            return model

        except Exception as e:
            logger.exception(f"Error training model: {e}")
            return None

    def _extract_rules_from_tree(self, model: DecisionTreeClassifier, feature_names: List[str]) -> List[ExtractedRule]:
        """استخراج القواعد من الشجرة"""
        rules = []

        tree = model.tree_
        feature_importance = dict(zip(feature_names, model.feature_importances_))

        def extract_rules_recursive(node_id: int, path_rules: List[Tuple]):
            """استخراج القواعد بشكل recursive"""
            # If leaf node
            if tree.children_left[node_id] == tree.children_right[node_id]:
                # Get the class with most samples
                class_idx = np.argmax(tree.value[node_id])
                samples = tree.n_node_samples[node_id]

                # Only rules that lead to class 1 (positive class)
                if class_idx == 1 and samples >= self.min_samples_leaf:
                    for feature_idx, threshold, operator in path_rules:
                        feature_name = feature_names[feature_idx]
                        importance = feature_importance.get(feature_name, 0)

                        rule = ExtractedRule(
                            condition=f"{feature_name} {operator} {threshold:.4f}",
                            mq4_code=self._convert_to_mq4(feature_name, operator, threshold),
                            indicator=feature_name,
                            operator=operator,
                            threshold=threshold,
                            confidence=tree.value[node_id][0][1] / samples,
                            samples=samples,
                            importance=importance
                        )
                        rules.append(rule)
                return

            # Internal node
            feature_idx = tree.feature[node_id]
            threshold = tree.threshold[node_id]

            # Left child (<=)
            left_path = path_rules + [(feature_idx, threshold, '<=')]
            extract_rules_recursive(tree.children_left[node_id], left_path)

            # Right child (>)
            right_path = path_rules + [(feature_idx, threshold, '>')]
            extract_rules_recursive(tree.children_right[node_id], right_path)

        extract_rules_recursive(0, [])

        # Remove duplicates and sort by importance
        unique_rules = {}
        for rule in rules:
            key = (rule.indicator, rule.operator)
            if key not in unique_rules or rule.importance > unique_rules[key].importance:
                unique_rules[key] = rule

        sorted_rules = sorted(unique_rules.values(), key=lambda r: r.importance, reverse=True)

        return sorted_rules[:10]  # Top 10 rules

    def _convert_to_mq4(self, feature_name: str, operator: str, threshold: float) -> str:
        """تحويل الشرط لكود MQ4"""
        # Parse feature name (e.g., "RSI_14_H1")
        parts = feature_name.split('_')

        if len(parts) >= 3:
            # Indicator_Period_Timeframe format
            indicator_base = '_'.join(parts[:-1])  # e.g., "RSI_14"
            timeframe = parts[-1]  # e.g., "H1"
        elif len(parts) == 2:
            indicator_base = parts[0]
            timeframe = parts[1] if parts[1] in TIMEFRAME_MAP else 'H1'
        else:
            indicator_base = feature_name
            timeframe = 'H1'

        # Get MQ4 function
        mq4_func = None
        for key, value in INDICATOR_TO_MQ4.items():
            if key in indicator_base:
                tf_const = TIMEFRAME_MAP.get(timeframe, 'PERIOD_H1')
                mq4_func = value.replace('{tf}', tf_const)
                break

        if mq4_func is None:
            # Fallback for unknown indicators
            return f"// {feature_name} {operator} {threshold:.4f}"

        # Format threshold
        if abs(threshold) < 0.01:
            threshold_str = f"{threshold:.6f}"
        elif abs(threshold) < 1:
            threshold_str = f"{threshold:.4f}"
        else:
            threshold_str = f"{threshold:.2f}"

        return f"{mq4_func} {operator} {threshold_str}"

    def _create_pattern(self,
                       name: str,
                       pattern_type: str,
                       rules: List[ExtractedRule],
                       model: DecisionTreeClassifier,
                       X: pd.DataFrame,
                       y: pd.Series) -> Optional[DetectedPattern]:
        """إنشاء نمط من القواعد"""
        if not rules:
            return None

        # Combined condition
        conditions = [r.condition for r in rules]
        combined = ' && '.join(conditions)

        # MQ4 code
        mq4_parts = [r.mq4_code for r in rules if not r.mq4_code.startswith('//')]
        mq4_code = ' && '.join(mq4_parts) if mq4_parts else '// No valid MQ4 code'

        # Calculate accuracy
        y_pred = model.predict(X)
        accuracy = accuracy_score(y, y_pred)

        # Confidence
        confidence = np.mean([r.confidence for r in rules])

        # Samples matched
        samples_matched = int(np.sum((y == 1) & (y_pred == 1)))

        return DetectedPattern(
            name=name,
            pattern_type=pattern_type,
            rules=rules,
            combined_condition=combined,
            mq4_code=mq4_code,
            confidence=confidence,
            accuracy=accuracy,
            samples_matched=samples_matched
        )

    def _detect_trailing_stop_pattern(self, analyzer: ComprehensiveLogAnalyzer) -> Optional[DetectedPattern]:
        """اكتشاف نمط Trailing Stop"""
        # TODO: Implement specific trailing stop detection
        return None

    def _detect_breakeven_pattern(self, analyzer: ComprehensiveLogAnalyzer) -> Optional[DetectedPattern]:
        """اكتشاف نمط Breakeven"""
        # TODO: Implement breakeven detection
        return None

    def _detect_atr_sl_pattern(self, analyzer: ComprehensiveLogAnalyzer, rules: List[ExtractedRule]) -> Optional[DetectedPattern]:
        """اكتشاف SL بناءً على ATR"""
        atr_rules = [r for r in rules if 'ATR' in r.indicator]
        if atr_rules:
            return DetectedPattern(
                name='ATR_Based_SL',
                pattern_type='modify_sl_atr',
                rules=atr_rules,
                combined_condition=' && '.join([r.condition for r in atr_rules]),
                mq4_code=' && '.join([r.mq4_code for r in atr_rules]),
                confidence=np.mean([r.confidence for r in atr_rules]),
                accuracy=0.0,
                samples_matched=sum(r.samples for r in atr_rules)
            )
        return None

    def _get_combined_feature_importance(self) -> Dict[str, float]:
        """جمع أهمية الميزات من كل النماذج"""
        combined = {}

        for model_name, importances in self.feature_importance.items():
            for feature, importance in importances.items():
                if feature not in combined:
                    combined[feature] = 0
                combined[feature] += importance

        # Normalize
        total = sum(combined.values())
        if total > 0:
            combined = {k: v / total for k, v in combined.items()}

        return combined

    def save_result(self, path: str):
        """حفظ النتيجة"""
        if self.result is None:
            logger.warning("No result to save")
            return

        filepath = Path(path)
        filepath.parent.mkdir(parents=True, exist_ok=True)

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.result.to_dict(), f, ensure_ascii=False, indent=2)

        logger.info(f"💾 Result saved to {filepath}")

    def save_models(self, directory: str):
        """حفظ النماذج"""
        dir_path = Path(directory)
        dir_path.mkdir(parents=True, exist_ok=True)

        for name, model in self.models.items():
            filepath = dir_path / f"{name}_model.pkl"
            with open(filepath, 'wb') as f:
                pickle.dump(model, f)

        logger.info(f"💾 Models saved to {directory}")

    def get_decision_tree_visualization(self, model_name: str) -> str:
        """الحصول على تمثيل نصي للشجرة"""
        if model_name not in self.models:
            return "Model not found"

        model = self.models[model_name]
        features = self.feature_names.get(model_name, [])

        return export_text(model, feature_names=features)


# ============================================
# Test
# ============================================

if __name__ == "__main__":
    # Test
    print("🔍 ML Pattern Detector Test\n")

    # Load data
    analyzer = ComprehensiveLogAnalyzer()

    if analyzer.load():
        # Detect patterns
        detector = MLPatternDetector(max_depth=4, min_samples_leaf=5)
        result = detector.analyze(analyzer)

        print("\n📊 Results:")
        print(f"   Total trades: {result.total_trades_analyzed}")
        print(f"   BUY patterns: {len(result.entry_buy_patterns)}")
        print(f"   SELL patterns: {len(result.entry_sell_patterns)}")
        print(f"   SL patterns: {len(result.sl_modification_patterns)}")

        print("\n🎯 Best Indicators:")
        for i, ind in enumerate(result.best_indicators[:10], 1):
            imp = result.feature_importance.get(ind, 0)
            print(f"   {i}. {ind}: {imp:.4f}")

        # Show rules
        print("\n📋 Extracted Rules:")
        for pattern in result.entry_buy_patterns:
            print(f"\n   {pattern.name}:")
            for rule in pattern.rules[:5]:
                print(f"      - {rule.condition}")
                print(f"        MQ4: {rule.mq4_code}")

        # Save
        detector.save_result("./output/ml_patterns.json")

    else:
        print("❌ No data loaded. Run UltimateTradeLogger first.")
