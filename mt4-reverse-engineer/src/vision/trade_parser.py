"""
Trade Parser
يحلل النص المستخرج من Claude ويحوله لبيانات منظمة
"""

import re
import json
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
from loguru import logger

from .models import (
    TradeInfo, TradeType, MarketState, BotDecision,
    DecisionType, AnalysisResult
)


class TradeParser:
    """
    يحلل استجابة Claude Vision ويستخرج معلومات الصفقات
    """

    def __init__(self):
        self._previous_state: Optional[MarketState] = None
        self._trade_cache: Dict[int, TradeInfo] = {}  # ticket -> TradeInfo

    def parse_response(self, response: str, timestamp: datetime) -> AnalysisResult:
        """
        يحلل استجابة Claude Vision الكاملة
        """
        result = AnalysisResult(
            timestamp=timestamp,
            raw_response=response
        )

        try:
            # محاولة استخراج JSON من الاستجابة
            data = self._extract_json(response)

            if data:
                # تحليل حالة السوق
                result.market_state = self._parse_market_state(data, timestamp)

                # اكتشاف القرارات الجديدة
                if result.market_state:
                    result.decisions_detected = self._detect_decisions(
                        result.market_state,
                        self._previous_state
                    )

                    # تحديث الحالة السابقة
                    self._previous_state = result.market_state

                result.confidence = data.get('confidence', 0.8)
            else:
                result.errors.append("لم أستطع استخراج JSON من الاستجابة")

        except Exception as e:
            logger.error(f"خطأ في التحليل: {e}")
            result.errors.append(str(e))

        return result

    def _extract_json(self, text: str) -> Optional[Dict[str, Any]]:
        """
        يستخرج JSON من النص
        """
        # البحث عن JSON block
        json_patterns = [
            r'```json\s*([\s\S]*?)\s*```',
            r'```\s*([\s\S]*?)\s*```',
            r'\{[\s\S]*\}'
        ]

        for pattern in json_patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                try:
                    return json.loads(match)
                except json.JSONDecodeError:
                    continue

        # محاولة تحليل النص كاملاً
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        return None

    def _parse_market_state(self, data: Dict[str, Any], timestamp: datetime) -> Optional[MarketState]:
        """
        يحلل حالة السوق من البيانات
        """
        try:
            state = MarketState(
                timestamp=timestamp,
                symbol=data.get('symbol', 'UNKNOWN'),
                bid=float(data.get('bid', 0)),
                ask=float(data.get('ask', 0)),
                spread=float(data.get('spread', 0)),
                balance=data.get('balance'),
                equity=data.get('equity'),
                margin=data.get('margin'),
                free_margin=data.get('free_margin')
            )

            # تحليل الصفقات المفتوحة
            trades_data = data.get('trades', data.get('open_trades', []))
            for trade_data in trades_data:
                trade = self._parse_trade(trade_data)
                if trade:
                    state.open_trades.append(trade)
                    self._trade_cache[trade.ticket] = trade

            return state

        except Exception as e:
            logger.error(f"خطأ في تحليل حالة السوق: {e}")
            return None

    def _parse_trade(self, data: Dict[str, Any]) -> Optional[TradeInfo]:
        """
        يحلل صفقة واحدة
        """
        try:
            # تحديد نوع الصفقة
            trade_type_str = str(data.get('type', 'buy')).lower()
            trade_type_map = {
                'buy': TradeType.BUY,
                'sell': TradeType.SELL,
                'buy_limit': TradeType.BUY_LIMIT,
                'sell_limit': TradeType.SELL_LIMIT,
                'buy_stop': TradeType.BUY_STOP,
                'sell_stop': TradeType.SELL_STOP,
            }
            trade_type = trade_type_map.get(trade_type_str, TradeType.BUY)

            return TradeInfo(
                ticket=int(data.get('ticket', data.get('order', 0))),
                symbol=data.get('symbol', 'UNKNOWN'),
                trade_type=trade_type,
                volume=float(data.get('volume', data.get('lots', 0.01))),
                open_price=float(data.get('open_price', data.get('price', 0))),
                current_price=float(data.get('current_price', data.get('price', 0))),
                stop_loss=self._parse_float(data.get('sl', data.get('stop_loss'))),
                take_profit=self._parse_float(data.get('tp', data.get('take_profit'))),
                profit=float(data.get('profit', 0)),
                comment=data.get('comment'),
                magic_number=data.get('magic', data.get('magic_number'))
            )

        except Exception as e:
            logger.error(f"خطأ في تحليل الصفقة: {e}")
            return None

    def _parse_float(self, value) -> Optional[float]:
        """
        يحول القيمة لـ float بأمان
        """
        if value is None:
            return None
        try:
            f = float(value)
            return f if f != 0 else None
        except (ValueError, TypeError):
            return None

    def _detect_decisions(
            self,
            current: MarketState,
            previous: Optional[MarketState]
    ) -> List[BotDecision]:
        """
        يكتشف القرارات بمقارنة الحالة الحالية مع السابقة
        """
        decisions = []

        if previous is None:
            # أول مرة - كل الصفقات المفتوحة تعتبر قرارات
            for trade in current.open_trades:
                decisions.append(BotDecision(
                    timestamp=current.timestamp,
                    decision_type=DecisionType.OPEN_TRADE,
                    trade_info=trade,
                    market_state=current
                ))
            return decisions

        # المقارنة بين الحالتين
        current_tickets = {t.ticket for t in current.open_trades}
        previous_tickets = {t.ticket for t in previous.open_trades}

        # صفقات جديدة (تم فتحها)
        new_tickets = current_tickets - previous_tickets
        for trade in current.open_trades:
            if trade.ticket in new_tickets:
                logger.info(f"🟢 صفقة جديدة: {trade.trade_type.value} {trade.symbol}")
                decisions.append(BotDecision(
                    timestamp=current.timestamp,
                    decision_type=DecisionType.OPEN_TRADE,
                    trade_info=trade,
                    market_state=current
                ))

        # صفقات أُغلقت
        closed_tickets = previous_tickets - current_tickets
        for prev_trade in previous.open_trades:
            if prev_trade.ticket in closed_tickets:
                logger.info(f"🔴 صفقة أُغلقت: {prev_trade.ticket}")
                decisions.append(BotDecision(
                    timestamp=current.timestamp,
                    decision_type=DecisionType.CLOSE_TRADE,
                    trade_info=prev_trade,
                    market_state=current
                ))

        # صفقات تم تعديلها
        for curr_trade in current.open_trades:
            if curr_trade.ticket in previous_tickets:
                prev_trade = self._trade_cache.get(curr_trade.ticket)
                if prev_trade:
                    modifications = self._detect_modifications(prev_trade, curr_trade)
                    if modifications:
                        decisions.append(BotDecision(
                            timestamp=current.timestamp,
                            decision_type=modifications['type'],
                            trade_info=curr_trade,
                            old_sl=modifications.get('old_sl'),
                            new_sl=modifications.get('new_sl'),
                            old_tp=modifications.get('old_tp'),
                            new_tp=modifications.get('new_tp'),
                            market_state=current
                        ))

        return decisions

    def _detect_modifications(
            self,
            old: TradeInfo,
            new: TradeInfo
    ) -> Optional[Dict[str, Any]]:
        """
        يكتشف التعديلات على صفقة
        """
        sl_changed = old.stop_loss != new.stop_loss
        tp_changed = old.take_profit != new.take_profit

        if sl_changed and tp_changed:
            logger.info(f"🔄 تعديل SL و TP للصفقة {new.ticket}")
            return {
                'type': DecisionType.MODIFY_BOTH,
                'old_sl': old.stop_loss,
                'new_sl': new.stop_loss,
                'old_tp': old.take_profit,
                'new_tp': new.take_profit
            }
        elif sl_changed:
            logger.info(f"🔄 تعديل SL للصفقة {new.ticket}: {old.stop_loss} -> {new.stop_loss}")
            return {
                'type': DecisionType.MODIFY_SL,
                'old_sl': old.stop_loss,
                'new_sl': new.stop_loss
            }
        elif tp_changed:
            logger.info(f"🔄 تعديل TP للصفقة {new.ticket}: {old.take_profit} -> {new.take_profit}")
            return {
                'type': DecisionType.MODIFY_TP,
                'old_tp': old.take_profit,
                'new_tp': new.take_profit
            }

        return None

    def get_trade_history(self) -> List[TradeInfo]:
        """
        يرجع جميع الصفقات المُسجَّلة
        """
        return list(self._trade_cache.values())

    def clear_cache(self):
        """
        يمسح الذاكرة المؤقتة
        """
        self._previous_state = None
        self._trade_cache.clear()
