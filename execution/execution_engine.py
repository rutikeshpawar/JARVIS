"""
Execution engine for JARVIS Nifty 50 Options AI.

Handles order placement, position management, and trade execution.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from typing import Dict, Any, List, Optional, Tuple
from enum import Enum
import uuid

from utils.logger import get_logger
from utils.config_loader import config
from utils.time_utils import market_time
from risk.risk_manager import RiskManager

logger = get_logger(__name__)


class OrderType(Enum):
    """Order types."""
    MARKET = "MARKET"
    LIMIT = "LIMIT"


class OrderStatus(Enum):
    """Order status."""
    PENDING = "PENDING"
    PLACED = "PLACED"
    FILLED = "FILLED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


class ProductType(Enum):
    """Product types."""
    INTRADAY = "INTRADAY"
    CARRYFORWARD = "CARRYFORWARD"


@dataclass
class Order:
    """Order data structure."""
    order_id: str
    symbol: str
    exchange: str
    direction: str  # "BUY" or "SELL"
    order_type: OrderType
    product_type: ProductType
    quantity: int
    price: Optional[float]  # None for market orders
    trigger_price: Optional[float]
    status: OrderStatus
    timestamp: datetime
    filled_quantity: int = 0
    filled_price: float = 0.0
    rejection_reason: str = ""
    broker_order_id: str = ""


@dataclass
class Position:
    """Position data structure."""
    position_id: str
    symbol: str
    direction: str  # "LONG" or "SHORT"
    quantity: int
    entry_price: float
    current_price: float
    unrealized_pnl: float
    realized_pnl: float
    entry_time: datetime
    exit_time: Optional[datetime]
    exit_price: Optional[float]
    status: str  # "OPEN", "CLOSED", "PARTIALLY_CLOSED"


class ExecutionEngine:
    """Centralized execution engine."""
    
    def __init__(self, config_obj, data_manager, risk_manager: RiskManager) -> None:
        self.config = config_obj
        self.data_manager = data_manager
        self.risk_manager = risk_manager
        self.logger = get_logger(__name__)
        
        # Execution configuration
        self.broker_config = self.config.get('broker_config', {})
        self.broker_primary = self.config.get('broker', {}).get('primary', 'angelone')
        self.broker_backup = self.config.get('broker', {}).get('backup', 'upstox')
        self.auto_failover = self.config.get('broker', {}).get('auto_failover', True)
        
        # Order and position tracking
        self.orders: Dict[str, Order] = {}
        self.positions: Dict[str, Position] = {}
        
        # Execution state
        self.current_broker = self.broker_primary
        self.broker_failures = 0
        self.last_order_time: Optional[datetime] = None
        
        # Rate limiting
        self.rate_limit_delay = 1.0 / self.broker_config.get(self.broker_primary, {}).get('rate_limit_per_second', 3)
    
    def place_order(self, order_params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Place order through broker.
        
        Args:
            order_params: Order parameters
        
        Returns:
            Order result
        """
        try:
            # Validate order parameters
            validation_result = self._validate_order_params(order_params)
            if not validation_result['valid']:
                return {
                    'success': False,
                    'order_id': '',
                    'reason': validation_result['reason']
                }
            
            # Check rate limiting
            if self.last_order_time:
                time_since_last = (datetime.now() - self.last_order_time).total_seconds()
                if time_since_last < self.rate_limit_delay:
                    import time
                    time.sleep(self.rate_limit_delay - time_since_last)
            
            # Generate order ID
            order_id = str(uuid.uuid4())
            
            # Create order object
            order = Order(
                order_id=order_id,
                symbol=order_params['symbol'],
                exchange=order_params['exchange'],
                direction=order_params['direction'],
                order_type=OrderType(order_params['order_type']),
                product_type=ProductType(order_params['product_type']),
                quantity=order_params['quantity'],
                price=order_params.get('price'),
                trigger_price=order_params.get('trigger_price'),
                status=OrderStatus.PENDING,
                timestamp=datetime.now()
            )
            
            # Store order
            self.orders[order_id] = order
            
            # Place order through broker
            broker_result = self._place_order_through_broker(order)
            
            if broker_result['status'] == 'SUCCESS':
                order.status = OrderStatus.PLACED
                order.broker_order_id = broker_result['order_id']
                self.last_order_time = datetime.now()
                
                self.logger.info(f"Order placed successfully: {order_id} -> {broker_result['order_id']}")
                
                return {
                    'success': True,
                    'order_id': order_id,
                    'broker_order_id': broker_result['order_id'],
                    'message': broker_result['message']
                }
            else:
                order.status = OrderStatus.REJECTED
                order.rejection_reason = broker_result['message']
                
                self.logger.error(f"Order rejected: {order_id} - {broker_result['message']}")
                
                return {
                    'success': False,
                    'order_id': order_id,
                    'reason': broker_result['message']
                }
            
        except Exception as e:
            self.logger.error(f"Failed to place order: {e}")
            return {
                'success': False,
                'order_id': '',
                'reason': str(e)
            }
    
    def _validate_order_params(self, order_params: Dict[str, Any]) -> Dict[str, Any]:
        """Validate order parameters."""
        try:
            required_fields = ['symbol', 'exchange', 'direction', 'order_type', 'product_type', 'quantity']
            
            for field in required_fields:
                if field not in order_params:
                    return {'valid': False, 'reason': f'Missing required field: {field}'}
            
            # Validate direction
            if order_params['direction'] not in ['BUY', 'SELL']:
                return {'valid': False, 'reason': 'Invalid direction'}
            
            # Validate order type
            if order_params['order_type'] not in ['MARKET', 'LIMIT']:
                return {'valid': False, 'reason': 'Invalid order type'}
            
            # Validate product type
            if order_params['product_type'] not in ['INTRADAY', 'CARRYFORWARD']:
                return {'valid': False, 'reason': 'Invalid product type'}
            
            # Validate quantity
            if order_params['quantity'] <= 0:
                return {'valid': False, 'reason': 'Invalid quantity'}
            
            # Validate limit order price
            if order_params['order_type'] == 'LIMIT' and 'price' not in order_params:
                return {'valid': False, 'reason': 'Limit order requires price'}
            
            return {'valid': True, 'reason': ''}
            
        except Exception as e:
            return {'valid': False, 'reason': str(e)}
    
    def _place_order_through_broker(self, order: Order) -> Dict[str, Any]:
        """Place order through current broker."""
        try:
            # Try primary broker first
            result = self._execute_broker_order(order, self.current_broker)
            
            if result['status'] == 'SUCCESS':
                self.broker_failures = 0
                return result
            
            # Handle failure
            self.broker_failures += 1
            self.logger.warning(f"Order failed with {self.current_broker}: {result['message']}")
            
            # Try failover if enabled
            if self.auto_failover and self.current_broker == self.broker_primary:
                self.logger.info("Attempting failover to backup broker")
                self.current_broker = self.broker_backup
                
                # Try backup broker
                backup_result = self._execute_broker_order(order, self.current_broker)
                
                if backup_result['status'] == 'SUCCESS':
                    self.broker_failures = 0
                    self.logger.info(f"Failover successful: {backup_result['message']}")
                    return backup_result
                else:
                    self.logger.error(f"Failover failed: {backup_result['message']}")
                    return backup_result
            
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to place order through broker: {e}")
            return {
                'status': 'ERROR',
                'order_id': '',
                'message': str(e)
            }
    
    def _execute_broker_order(self, order: Order, broker_name: str) -> Dict[str, Any]:
        """Execute order through specific broker."""
        try:
            if broker_name == 'angelone':
                return self._execute_angelone_order(order)
            elif broker_name == 'upstox':
                return self._execute_upstox_order(order)
            else:
                return {
                    'status': 'ERROR',
                    'order_id': '',
                    'message': f'Unknown broker: {broker_name}'
                }
            
        except Exception as e:
            self.logger.error(f"Failed to execute order through {broker_name}: {e}")
            return {
                'status': 'ERROR',
                'order_id': '',
                'message': str(e)
            }
    
    def _execute_angelone_order(self, order: Order) -> Dict[str, Any]:
        """Execute order through AngelOne."""
        try:
            # Get AngelOne feed
            angelone_feed = self.data_manager.angelone_feed
            
            if not angelone_feed:
                return {
                    'status': 'ERROR',
                    'order_id': '',
                    'message': 'AngelOne feed not available'
                }
            
            # Prepare order parameters
            order_params = {
                'variety': 'NORMAL',
                'tradingsymbol': order.symbol,
                'symboltoken': self._get_symbol_token(order.symbol, 'angelone'),
                'transactiontype': order.direction,
                'exchange': order.exchange,
                'ordertype': order.order_type.value,
                'producttype': order.product_type.value,
                'duration': 'DAY',
                'price': str(order.price) if order.price else '0',
                'squareoff': '0',
                'stoploss': '0',
                'quantity': str(order.quantity)
            }
            
            # Place order
            result = angelone_feed.place_order(order_params)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to execute AngelOne order: {e}")
            return {
                'status': 'ERROR',
                'order_id': '',
                'message': str(e)
            }
    
    def _execute_upstox_order(self, order: Order) -> Dict[str, Any]:
        """Execute order through Upstox."""
        try:
            # Get Upstox feed
            upstox_feed = self.data_manager.upstox_feed
            
            if not upstox_feed:
                return {
                    'status': 'ERROR',
                    'order_id': '',
                    'message': 'Upstox feed not available'
                }
            
            # Prepare order parameters
            order_params = {
                'instrument_token': self._get_symbol_token(order.symbol, 'upstox'),
                'order_type': order.order_type.value,
                'transaction_type': order.direction,
                'product': order.product_type.value,
                'validity': 'DAY',
                'price': order.price,
                'quantity': order.quantity,
                'disclosed_quantity': order.quantity,
                'trigger_price': order.trigger_price,
                'is_amo': False
            }
            
            # Place order
            result = upstox_feed.place_order(order_params)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to execute Upstox order: {e}")
            return {
                'status': 'ERROR',
                'order_id': '',
                'message': str(e)
            }
    
    def _get_symbol_token(self, symbol: str, broker: str) -> str:
        """Get symbol token for broker."""
        try:
            instruments = self.broker_config.get('instruments', {})
            
            if broker == 'angelone':
                return instruments.get('nifty', {}).get('angelone_token', '')
            elif broker == 'upstox':
                return instruments.get('nifty', {}).get('upstox_token', '')
            else:
                return ''
            
        except Exception as e:
            self.logger.error(f"Failed to get symbol token: {e}")
            return ''
    
    def cancel_order(self, order_id: str) -> Dict[str, Any]:
        """Cancel order."""
        try:
            if order_id not in self.orders:
                return {
                    'success': False,
                    'reason': 'Order not found'
                }
            
            order = self.orders[order_id]
            
            if order.status not in [OrderStatus.PENDING, OrderStatus.PLACED]:
                return {
                    'success': False,
                    'reason': f'Cannot cancel order in status: {order.status.value}'
                }
            
            # Cancel through broker
            cancel_result = self._cancel_order_through_broker(order)
            
            if cancel_result['success']:
                order.status = OrderStatus.CANCELLED
                self.logger.info(f"Order cancelled: {order_id}")
            else:
                self.logger.error(f"Failed to cancel order: {order_id} - {cancel_result['reason']}")
            
            return cancel_result
            
        except Exception as e:
            self.logger.error(f"Failed to cancel order: {e}")
            return {
                'success': False,
                'reason': str(e)
            }
    
    def _cancel_order_through_broker(self, order: Order) -> Dict[str, Any]:
        """Cancel order through broker."""
        try:
            # This would implement actual broker cancellation
            # For now, return success
            return {
                'success': True,
                'reason': 'Order cancelled successfully'
            }
            
        except Exception as e:
            self.logger.error(f"Failed to cancel order through broker: {e}")
            return {
                'success': False,
                'reason': str(e)
            }
    
    def update_order_status(self, order_id: str, status: OrderStatus, 
                          filled_quantity: int = 0, filled_price: float = 0.0) -> None:
        """Update order status."""
        try:
            if order_id not in self.orders:
                return
            
            order = self.orders[order_id]
            order.status = status
            order.filled_quantity = filled_quantity
            order.filled_price = filled_price
            
            # Handle order fills
            if status == OrderStatus.FILLED or status == OrderStatus.PARTIALLY_FILLED:
                self._handle_order_fill(order)
            
        except Exception as e:
            self.logger.error(f"Failed to update order status: {e}")
    
    def _handle_order_fill(self, order: Order) -> None:
        """Handle order fill to update positions."""
        try:
            # This would update position tracking based on order fills
            # For now, just log the fill
            self.logger.info(f"Order filled: {order.order_id} - {order.filled_quantity}@{order.filled_price}")
            
        except Exception as e:
            self.logger.error(f"Failed to handle order fill: {e}")
    
    def get_order_book(self) -> List[Dict[str, Any]]:
        """Get current order book."""
        try:
            order_book = []
            
            for order in self.orders.values():
                order_data = {
                    'order_id': order.order_id,
                    'symbol': order.symbol,
                    'direction': order.direction,
                    'order_type': order.order_type.value,
                    'product_type': order.product_type.value,
                    'quantity': order.quantity,
                    'price': order.price,
                    'status': order.status.value,
                    'timestamp': order.timestamp,
                    'filled_quantity': order.filled_quantity,
                    'filled_price': order.filled_price,
                    'broker_order_id': order.broker_order_id
                }
                order_book.append(order_data)
            
            return order_book
            
        except Exception as e:
            self.logger.error(f"Failed to get order book: {e}")
            return []
    
    def get_positions(self) -> List[Dict[str, Any]]:
        """Get current positions."""
        try:
            positions = []
            
            for position in self.positions.values():
                position_data = {
                    'position_id': position.position_id,
                    'symbol': position.symbol,
                    'direction': position.direction,
                    'quantity': position.quantity,
                    'entry_price': position.entry_price,
                    'current_price': position.current_price,
                    'unrealized_pnl': position.unrealized_pnl,
                    'realized_pnl': position.realized_pnl,
                    'entry_time': position.entry_time,
                    'exit_time': position.exit_time,
                    'exit_price': position.exit_price,
                    'status': position.status
                }
                positions.append(position_data)
            
            return positions
            
        except Exception as e:
            self.logger.error(f"Failed to get positions: {e}")
            return []
    
    def get_execution_status(self) -> Dict[str, Any]:
        """Get execution engine status."""
        try:
            return {
                'current_broker': self.current_broker,
                'broker_failures': self.broker_failures,
                'total_orders': len(self.orders),
                'open_orders': len([o for o in self.orders.values() if o.status in [OrderStatus.PENDING, OrderStatus.PLACED]]),
                'filled_orders': len([o for o in self.orders.values() if o.status == OrderStatus.FILLED]),
                'total_positions': len(self.positions),
                'open_positions': len([p for p in self.positions.values() if p.status == 'OPEN']),
                'last_order_time': self.last_order_time
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get execution status: {e}")
            return {}
    
    def reset_failover(self) -> bool:
        """Reset failover to primary broker."""
        try:
            if self.current_broker == self.broker_primary:
                return True  # Already on primary
            
            # Reset to primary
            self.current_broker = self.broker_primary
            self.broker_failures = 0
            
            self.logger.info("Failover reset to primary broker")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to reset failover: {e}")
            return False
