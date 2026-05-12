"""Message bus module for decoupled channel-agent communication."""

from uniflo.bus.events import InboundMessage, OutboundMessage
from uniflo.bus.queue import MessageBus

__all__ = ["MessageBus", "InboundMessage", "OutboundMessage"]
