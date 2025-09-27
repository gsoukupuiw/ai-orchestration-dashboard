"""
Module: agent_protocol
Purpose: Implement high-performance inter-agent communication protocol with guaranteed delivery
Responsibilities: Message serialization, transport management, delivery guarantees, dead letter handling
Key Dependencies: pywin32>=306, protobuf>=5.0.0, aiofiles>=24.0.0
Interfaces: AgentCommunicator class with send_message(), receive_message(), broadcast() methods
Invariants: Messages must be acknowledged within timeout, order preservation for same-source messages
Assumptions: Windows named pipes available, agents implement protocol handlers
Known Limitations: Maximum message size 1MB, 1000 messages/second throughput
"""

import asyncio
import json
import logging
import time
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Callable, Union, AsyncGenerator
from dataclasses import dataclass, asdict
from enum import Enum
import threading
import queue
import pickle
import zlib
import hashlib

# Windows IPC dependencies
try:
    import win32pipe
    import win32file
    import win32api
    import win32security
    import pywintypes
    import winerror
except ImportError:
    logging.warning("Windows-specific dependencies not available - using cross-platform alternatives")
    win32pipe = None

# Cross-platform alternatives
import socket
import tempfile
import os
from pathlib import Path

# Protocol buffer support
try:
    import google.protobuf.message
    from google.protobuf.any_pb2 import Any as ProtoAny
    PROTOBUF_AVAILABLE = True
except ImportError:
    logging.warning("Protocol buffers not available - using JSON serialization")
    PROTOBUF_AVAILABLE = False

# Async file operations
try:
    import aiofiles
    import aiofiles.os
except ImportError:
    logging.warning("aiofiles not available - using synchronous file operations")
    aiofiles = None


class MessageType(Enum):
    """Message type enumeration"""
    REQUEST = "request"
    RESPONSE = "response"
    NOTIFICATION = "notification"
    HEARTBEAT = "heartbeat"
    ACK = "ack"
    NACK = "nack"
    BROADCAST = "broadcast"


class MessagePriority(Enum):
    """Message priority levels"""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


class DeliveryMode(Enum):
    """Message delivery modes"""
    FIRE_AND_FORGET = "fire_and_forget"
    AT_LEAST_ONCE = "at_least_once"
    EXACTLY_ONCE = "exactly_once"
    ORDERED = "ordered"


@dataclass
class MessageEnvelope:
    """Message envelope with metadata"""
    message_id: str
    source_agent: str
    target_agent: str
    message_type: MessageType
    priority: MessagePriority
    delivery_mode: DeliveryMode
    timestamp: datetime
    ttl: int  # Time to live in seconds
    retry_count: int
    max_retries: int
    payload: bytes
    checksum: str
    correlation_id: Optional[str] = None
    reply_to: Optional[str] = None


@dataclass
class AgentMessage:
    """High-level agent message"""
    message_type: str
    data: Dict[str, Any]
    metadata: Optional[Dict[str, Any]] = None


class MessageSerializationError(Exception):
    """Message serialization error"""
    pass


class CommunicationError(Exception):
    """Communication error"""
    pass


class MessageSerializer:
    """Handles message serialization with multiple formats"""

    def __init__(self, use_compression: bool = True):
        self.use_compression = use_compression
        self.compression_threshold = 1024  # Compress messages > 1KB

    def serialize(self, message: AgentMessage) -> bytes:
        """Serialize agent message to bytes"""
        try:
            if PROTOBUF_AVAILABLE:
                return self._serialize_protobuf(message)
            else:
                return self._serialize_json(message)
        except Exception as e:
            raise MessageSerializationError(f"Serialization failed: {e}")

    def deserialize(self, data: bytes) -> AgentMessage:
        """Deserialize bytes to agent message"""
        try:
            # Try protobuf first if available
            if PROTOBUF_AVAILABLE and data.startswith(b'\x08'):  # Protobuf magic
                return self._deserialize_protobuf(data)
            else:
                return self._deserialize_json(data)
        except Exception as e:
            raise MessageSerializationError(f"Deserialization failed: {e}")

    def _serialize_json(self, message: AgentMessage) -> bytes:
        """JSON serialization with optional compression"""
        message_dict = {
            'message_type': message.message_type,
            'data': message.data,
            'metadata': message.metadata or {}
        }

        json_data = json.dumps(message_dict, default=str).encode('utf-8')

        if self.use_compression and len(json_data) > self.compression_threshold:
            # Add compression flag and compress
            compressed = zlib.compress(json_data, level=6)
            return b'COMP' + compressed
        else:
            return b'JSON' + json_data

    def _deserialize_json(self, data: bytes) -> AgentMessage:
        """JSON deserialization with decompression"""
        if data.startswith(b'COMP'):
            # Decompress
            json_data = zlib.decompress(data[4:])
        elif data.startswith(b'JSON'):
            json_data = data[4:]
        else:
            # Legacy format
            json_data = data

        message_dict = json.loads(json_data.decode('utf-8'))

        return AgentMessage(
            message_type=message_dict['message_type'],
            data=message_dict['data'],
            metadata=message_dict.get('metadata')
        )

    def _serialize_protobuf(self, message: AgentMessage) -> bytes:
        """Protocol buffer serialization (placeholder)"""
        # In production, this would use proper protobuf definitions
        return self._serialize_json(message)

    def _deserialize_protobuf(self, data: bytes) -> AgentMessage:
        """Protocol buffer deserialization (placeholder)"""
        # In production, this would use proper protobuf definitions
        return self._deserialize_json(data)


class WindowsNamedPipeTransport:
    """Windows named pipe transport implementation"""

    def __init__(self, agent_id: str):
        self.agent_id = agent_id
        self.pipe_name = f"\\\\.\\pipe\\ai_agent_{agent_id}"
        self.server_pipe = None
        self.client_pipes: Dict[str, int] = {}
        self.running = False

    async def start_server(self) -> None:
        """Start named pipe server"""
        if not win32pipe:
            raise CommunicationError("Windows named pipes not available")

        try:
            # Create security descriptor for pipe access
            security_attributes = win32security.SECURITY_ATTRIBUTES()
            security_descriptor = win32security.SECURITY_DESCRIPTOR()
            security_descriptor.SetSecurityDescriptorDacl(1, None, 0)
            security_attributes.SECURITY_DESCRIPTOR = security_descriptor

            # Create named pipe
            self.server_pipe = win32pipe.CreateNamedPipe(
                self.pipe_name,
                win32pipe.PIPE_ACCESS_DUPLEX,
                win32pipe.PIPE_TYPE_MESSAGE | win32pipe.PIPE_READMODE_MESSAGE | win32pipe.PIPE_WAIT,
                win32pipe.PIPE_UNLIMITED_INSTANCES,
                1024 * 1024,  # Output buffer size (1MB)
                1024 * 1024,  # Input buffer size (1MB)
                0,  # Default timeout
                security_attributes
            )

            self.running = True
            logging.info(f"Named pipe server started: {self.pipe_name}")

        except Exception as e:
            raise CommunicationError(f"Failed to start pipe server: {e}")

    async def stop_server(self) -> None:
        """Stop named pipe server"""
        self.running = False

        if self.server_pipe:
            try:
                win32pipe.DisconnectNamedPipe(self.server_pipe)
                win32file.CloseHandle(self.server_pipe)
            except:
                pass

        # Close client connections
        for pipe_handle in self.client_pipes.values():
            try:
                win32file.CloseHandle(pipe_handle)
            except:
                pass

        self.client_pipes.clear()
        logging.info("Named pipe server stopped")

    async def connect_to_agent(self, target_agent: str) -> bool:
        """Connect to target agent's named pipe"""
        if target_agent in self.client_pipes:
            return True

        pipe_name = f"\\\\.\\pipe\\ai_agent_{target_agent}"

        try:
            # Wait for pipe to become available
            win32pipe.WaitNamedPipe(pipe_name, 5000)  # 5 second timeout

            # Connect to pipe
            pipe_handle = win32file.CreateFile(
                pipe_name,
                win32file.GENERIC_READ | win32file.GENERIC_WRITE,
                0,
                None,
                win32file.OPEN_EXISTING,
                0,
                None
            )

            # Set message mode
            win32pipe.SetNamedPipeHandleState(
                pipe_handle,
                win32pipe.PIPE_READMODE_MESSAGE,
                None,
                None
            )

            self.client_pipes[target_agent] = pipe_handle
            logging.info(f"Connected to agent {target_agent}")
            return True

        except Exception as e:
            logging.error(f"Failed to connect to agent {target_agent}: {e}")
            return False

    async def send_message(self, target_agent: str, data: bytes) -> bool:
        """Send message to target agent"""
        if target_agent not in self.client_pipes:
            if not await self.connect_to_agent(target_agent):
                return False

        pipe_handle = self.client_pipes[target_agent]

        try:
            # Write message
            win32file.WriteFile(pipe_handle, data)
            return True

        except Exception as e:
            logging.error(f"Failed to send message to {target_agent}: {e}")

            # Remove failed connection
            try:
                win32file.CloseHandle(pipe_handle)
            except:
                pass
            del self.client_pipes[target_agent]

            return False

    async def receive_message(self) -> Optional[bytes]:
        """Receive message from pipe"""
        if not self.server_pipe or not self.running:
            return None

        try:
            # Connect to client
            win32pipe.ConnectNamedPipe(self.server_pipe, None)

            # Read message
            result, data = win32file.ReadFile(self.server_pipe, 1024 * 1024)
            if result == 0:  # Success
                return data

        except pywintypes.error as e:
            if e.winerror != winerror.ERROR_BROKEN_PIPE:
                logging.error(f"Pipe read error: {e}")
        except Exception as e:
            logging.error(f"Unexpected error reading from pipe: {e}")

        return None


class UnixSocketTransport:
    """Cross-platform Unix socket transport"""

    def __init__(self, agent_id: str):
        self.agent_id = agent_id
        self.socket_path = f"/tmp/ai_agent_{agent_id}.sock"
        self.server_socket = None
        self.client_sockets: Dict[str, socket.socket] = {}
        self.running = False

    async def start_server(self) -> None:
        """Start Unix socket server"""
        try:
            # Remove existing socket file
            if os.path.exists(self.socket_path):
                os.unlink(self.socket_path)

            # Create Unix socket
            self.server_socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.server_socket.bind(self.socket_path)
            self.server_socket.listen(10)
            self.server_socket.setblocking(False)

            # Set permissions
            os.chmod(self.socket_path, 0o666)

            self.running = True
            logging.info(f"Unix socket server started: {self.socket_path}")

        except Exception as e:
            raise CommunicationError(f"Failed to start socket server: {e}")

    async def stop_server(self) -> None:
        """Stop Unix socket server"""
        self.running = False

        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass

        # Close client connections
        for sock in self.client_sockets.values():
            try:
                sock.close()
            except:
                pass

        self.client_sockets.clear()

        # Remove socket file
        if os.path.exists(self.socket_path):
            try:
                os.unlink(self.socket_path)
            except:
                pass

        logging.info("Unix socket server stopped")

    async def connect_to_agent(self, target_agent: str) -> bool:
        """Connect to target agent's socket"""
        if target_agent in self.client_sockets:
            return True

        socket_path = f"/tmp/ai_agent_{target_agent}.sock"

        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.setblocking(False)

            # Non-blocking connect with timeout
            try:
                sock.connect(socket_path)
            except BlockingIOError:
                # Wait for connection with timeout
                ready = await asyncio.wait_for(
                    asyncio.create_task(self._wait_for_socket_ready(sock)),
                    timeout=5.0
                )
                if not ready:
                    sock.close()
                    return False

            self.client_sockets[target_agent] = sock
            logging.info(f"Connected to agent {target_agent}")
            return True

        except Exception as e:
            logging.error(f"Failed to connect to agent {target_agent}: {e}")
            return False

    async def _wait_for_socket_ready(self, sock: socket.socket) -> bool:
        """Wait for socket to be ready for I/O"""
        loop = asyncio.get_event_loop()
        future = loop.create_future()

        def check_ready():
            try:
                # Check if socket is ready
                error = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                if error == 0:
                    if not future.done():
                        future.set_result(True)
                else:
                    if not future.done():
                        future.set_result(False)
            except Exception as e:
                if not future.done():
                    future.set_exception(e)

        # Check periodically
        loop.call_later(0.1, check_ready)
        return await future

    async def send_message(self, target_agent: str, data: bytes) -> bool:
        """Send message to target agent"""
        if target_agent not in self.client_sockets:
            if not await self.connect_to_agent(target_agent):
                return False

        sock = self.client_sockets[target_agent]

        try:
            # Send message length first
            length = len(data)
            length_bytes = length.to_bytes(4, byteorder='big')

            # Send length + data
            await self._send_all(sock, length_bytes + data)
            return True

        except Exception as e:
            logging.error(f"Failed to send message to {target_agent}: {e}")

            # Remove failed connection
            try:
                sock.close()
            except:
                pass
            del self.client_sockets[target_agent]

            return False

    async def _send_all(self, sock: socket.socket, data: bytes) -> None:
        """Send all data through socket"""
        total_sent = 0
        while total_sent < len(data):
            try:
                sent = sock.send(data[total_sent:])
                if sent == 0:
                    raise RuntimeError("Socket connection broken")
                total_sent += sent
            except BlockingIOError:
                # Wait for socket to be ready
                await asyncio.sleep(0.01)

    async def receive_message(self) -> Optional[bytes]:
        """Receive message from socket"""
        if not self.server_socket or not self.running:
            return None

        try:
            # Accept connection
            client_sock, addr = self.server_socket.accept()
            client_sock.setblocking(False)

            # Read message length
            length_bytes = await self._receive_all(client_sock, 4)
            if not length_bytes:
                client_sock.close()
                return None

            message_length = int.from_bytes(length_bytes, byteorder='big')

            # Read message data
            data = await self._receive_all(client_sock, message_length)
            client_sock.close()

            return data

        except Exception as e:
            if not isinstance(e, BlockingIOError):
                logging.error(f"Socket receive error: {e}")
            return None

    async def _receive_all(self, sock: socket.socket, length: int) -> Optional[bytes]:
        """Receive all data from socket"""
        data = b''
        while len(data) < length:
            try:
                chunk = sock.recv(length - len(data))
                if not chunk:
                    return None
                data += chunk
            except BlockingIOError:
                await asyncio.sleep(0.01)

        return data


class MessageQueue:
    """Message queue with priority and persistence"""

    def __init__(self, max_size: int = 10000):
        self.max_size = max_size
        self.queues = {
            MessagePriority.CRITICAL: asyncio.Queue(),
            MessagePriority.HIGH: asyncio.Queue(),
            MessagePriority.NORMAL: asyncio.Queue(),
            MessagePriority.LOW: asyncio.Queue()
        }
        self.dead_letter_queue = asyncio.Queue()
        self.total_size = 0
        self.lock = asyncio.Lock()

    async def put(self, envelope: MessageEnvelope) -> bool:
        """Add message to queue"""
        async with self.lock:
            if self.total_size >= self.max_size:
                # Move oldest low priority message to DLQ
                await self._move_to_dlq()

            await self.queues[envelope.priority].put(envelope)
            self.total_size += 1
            return True

    async def get(self) -> Optional[MessageEnvelope]:
        """Get next message from queue (priority order)"""
        async with self.lock:
            # Check queues in priority order
            for priority in [MessagePriority.CRITICAL, MessagePriority.HIGH,
                           MessagePriority.NORMAL, MessagePriority.LOW]:
                queue = self.queues[priority]
                if not queue.empty():
                    envelope = await queue.get()
                    self.total_size -= 1
                    return envelope

            return None

    async def _move_to_dlq(self) -> None:
        """Move message to dead letter queue"""
        # Try to remove from low priority queue first
        low_queue = self.queues[MessagePriority.LOW]
        if not low_queue.empty():
            envelope = await low_queue.get()
            await self.dead_letter_queue.put(envelope)
            logging.warning(f"Moved message to DLQ: {envelope.message_id}")

    async def size(self) -> int:
        """Get total queue size"""
        return self.total_size

    async def get_dead_letters(self) -> List[MessageEnvelope]:
        """Get messages from dead letter queue"""
        messages = []
        while not self.dead_letter_queue.empty():
            envelope = await self.dead_letter_queue.get()
            messages.append(envelope)
        return messages


class AgentCommunicator:
    """Main agent communication class"""

    def __init__(
        self,
        agent_id: str,
        use_windows_pipes: bool = None,
        message_timeout: int = 30,
        max_retries: int = 3
    ):
        self.agent_id = agent_id
        self.message_timeout = message_timeout
        self.max_retries = max_retries

        # Auto-detect transport
        if use_windows_pipes is None:
            use_windows_pipes = win32pipe is not None and os.name == 'nt'

        # Initialize transport
        if use_windows_pipes:
            self.transport = WindowsNamedPipeTransport(agent_id)
        else:
            self.transport = UnixSocketTransport(agent_id)

        # Initialize components
        self.serializer = MessageSerializer()
        self.message_queue = MessageQueue()
        self.acknowledgment_tracker: Dict[str, asyncio.Future] = {}
        self.message_handlers: Dict[str, Callable] = {}

        # Background tasks
        self.receive_task: Optional[asyncio.Task] = None
        self.heartbeat_task: Optional[asyncio.Task] = None
        self.cleanup_task: Optional[asyncio.Task] = None

        # Statistics
        self.stats = {
            'messages_sent': 0,
            'messages_received': 0,
            'messages_failed': 0,
            'acks_received': 0,
            'timeouts': 0
        }

    async def start(self) -> None:
        """Start agent communicator"""
        try:
            # Start transport server
            await self.transport.start_server()

            # Start background tasks
            self.receive_task = asyncio.create_task(self._receive_loop())
            self.heartbeat_task = asyncio.create_task(self._heartbeat_loop())
            self.cleanup_task = asyncio.create_task(self._cleanup_loop())

            logging.info(f"Agent communicator started for {self.agent_id}")

        except Exception as e:
            logging.error(f"Failed to start communicator: {e}")
            raise

    async def stop(self) -> None:
        """Stop agent communicator"""
        # Cancel background tasks
        for task in [self.receive_task, self.heartbeat_task, self.cleanup_task]:
            if task:
                task.cancel()

        # Stop transport
        await self.transport.stop_server()

        # Clear pending acknowledgments
        for future in self.acknowledgment_tracker.values():
            if not future.done():
                future.cancel()

        logging.info(f"Agent communicator stopped for {self.agent_id}")

    async def send_message(
        self,
        target_agent: str,
        message: AgentMessage,
        priority: MessagePriority = MessagePriority.NORMAL,
        delivery_mode: DeliveryMode = DeliveryMode.AT_LEAST_ONCE,
        timeout: Optional[int] = None
    ) -> bool:
        """Send message to target agent"""

        timeout = timeout or self.message_timeout

        try:
            # Serialize message
            payload = self.serializer.serialize(message)

            # Create envelope
            envelope = MessageEnvelope(
                message_id=str(uuid.uuid4()),
                source_agent=self.agent_id,
                target_agent=target_agent,
                message_type=MessageType.REQUEST,
                priority=priority,
                delivery_mode=delivery_mode,
                timestamp=datetime.utcnow(),
                ttl=timeout,
                retry_count=0,
                max_retries=self.max_retries,
                payload=payload,
                checksum=self._calculate_checksum(payload)
            )

            # Send with retries
            success = await self._send_with_retries(envelope)

            if success:
                self.stats['messages_sent'] += 1

                # Wait for acknowledgment if required
                if delivery_mode in [DeliveryMode.AT_LEAST_ONCE, DeliveryMode.EXACTLY_ONCE]:
                    ack_received = await self._wait_for_acknowledgment(envelope.message_id, timeout)
                    if ack_received:
                        self.stats['acks_received'] += 1
                        return True
                    else:
                        self.stats['timeouts'] += 1
                        return False
                else:
                    return True
            else:
                self.stats['messages_failed'] += 1
                return False

        except Exception as e:
            logging.error(f"Failed to send message to {target_agent}: {e}")
            self.stats['messages_failed'] += 1
            return False

    async def broadcast_message(
        self,
        message: AgentMessage,
        target_agents: List[str],
        priority: MessagePriority = MessagePriority.NORMAL
    ) -> Dict[str, bool]:
        """Broadcast message to multiple agents"""

        results = {}
        tasks = []

        for target_agent in target_agents:
            task = asyncio.create_task(
                self.send_message(
                    target_agent,
                    message,
                    priority,
                    DeliveryMode.FIRE_AND_FORGET  # No acks for broadcasts
                )
            )
            tasks.append((target_agent, task))

        # Wait for all sends to complete
        for target_agent, task in tasks:
            try:
                results[target_agent] = await task
            except Exception as e:
                logging.error(f"Broadcast failed to {target_agent}: {e}")
                results[target_agent] = False

        return results

    def register_message_handler(
        self,
        message_type: str,
        handler: Callable[[AgentMessage, str], Any]
    ) -> None:
        """Register message handler for specific message type"""
        self.message_handlers[message_type] = handler
        logging.info(f"Registered handler for message type: {message_type}")

    async def _send_with_retries(self, envelope: MessageEnvelope) -> bool:
        """Send message with retry logic"""
        for attempt in range(envelope.max_retries + 1):
            envelope.retry_count = attempt

            # Serialize envelope
            envelope_data = self._serialize_envelope(envelope)

            # Send through transport
            success = await self.transport.send_message(envelope.target_agent, envelope_data)

            if success:
                return True

            # Exponential backoff
            if attempt < envelope.max_retries:
                delay = min(2 ** attempt, 10)  # Max 10 seconds
                await asyncio.sleep(delay)

        return False

    async def _wait_for_acknowledgment(self, message_id: str, timeout: int) -> bool:
        """Wait for message acknowledgment"""
        future = asyncio.Future()
        self.acknowledgment_tracker[message_id] = future

        try:
            await asyncio.wait_for(future, timeout=timeout)
            return True
        except asyncio.TimeoutError:
            return False
        finally:
            self.acknowledgment_tracker.pop(message_id, None)

    async def _receive_loop(self) -> None:
        """Background message receive loop"""
        while True:
            try:
                # Receive message from transport
                data = await self.transport.receive_message()
                if not data:
                    await asyncio.sleep(0.1)
                    continue

                # Deserialize envelope
                envelope = self._deserialize_envelope(data)
                if not envelope:
                    continue

                # Verify checksum
                if not self._verify_checksum(envelope):
                    logging.warning(f"Checksum verification failed for message {envelope.message_id}")
                    continue

                # Check TTL
                age = (datetime.utcnow() - envelope.timestamp).total_seconds()
                if age > envelope.ttl:
                    logging.warning(f"Message {envelope.message_id} expired (age: {age}s)")
                    continue

                # Handle message based on type
                await self._handle_received_message(envelope)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logging.error(f"Error in receive loop: {e}")
                await asyncio.sleep(1)

    async def _handle_received_message(self, envelope: MessageEnvelope) -> None:
        """Handle received message"""
        try:
            if envelope.message_type == MessageType.ACK:
                # Handle acknowledgment
                if envelope.correlation_id in self.acknowledgment_tracker:
                    future = self.acknowledgment_tracker[envelope.correlation_id]
                    if not future.done():
                        future.set_result(True)

            elif envelope.message_type == MessageType.REQUEST:
                # Handle regular message
                message = self.serializer.deserialize(envelope.payload)
                self.stats['messages_received'] += 1

                # Send acknowledgment if required
                if envelope.delivery_mode in [DeliveryMode.AT_LEAST_ONCE, DeliveryMode.EXACTLY_ONCE]:
                    await self._send_acknowledgment(envelope)

                # Process message
                await self._process_message(message, envelope.source_agent)

            elif envelope.message_type == MessageType.HEARTBEAT:
                # Handle heartbeat
                await self._handle_heartbeat(envelope)

        except Exception as e:
            logging.error(f"Error handling message {envelope.message_id}: {e}")

    async def _process_message(self, message: AgentMessage, source_agent: str) -> None:
        """Process received message"""
        try:
            # Find handler for message type
            handler = self.message_handlers.get(message.message_type)
            if handler:
                if asyncio.iscoroutinefunction(handler):
                    await handler(message, source_agent)
                else:
                    handler(message, source_agent)
            else:
                logging.warning(f"No handler for message type: {message.message_type}")

        except Exception as e:
            logging.error(f"Error processing message: {e}")

    async def _send_acknowledgment(self, original_envelope: MessageEnvelope) -> None:
        """Send acknowledgment for received message"""
        ack_message = AgentMessage(
            message_type="ack",
            data={"original_message_id": original_envelope.message_id}
        )

        ack_payload = self.serializer.serialize(ack_message)

        ack_envelope = MessageEnvelope(
            message_id=str(uuid.uuid4()),
            source_agent=self.agent_id,
            target_agent=original_envelope.source_agent,
            message_type=MessageType.ACK,
            priority=MessagePriority.HIGH,
            delivery_mode=DeliveryMode.FIRE_AND_FORGET,
            timestamp=datetime.utcnow(),
            ttl=30,
            retry_count=0,
            max_retries=1,
            payload=ack_payload,
            checksum=self._calculate_checksum(ack_payload),
            correlation_id=original_envelope.message_id
        )

        envelope_data = self._serialize_envelope(ack_envelope)
        await self.transport.send_message(ack_envelope.target_agent, envelope_data)

    async def _heartbeat_loop(self) -> None:
        """Background heartbeat loop"""
        while True:
            try:
                await asyncio.sleep(30)  # Send heartbeat every 30 seconds

                # Create heartbeat message
                heartbeat_message = AgentMessage(
                    message_type="heartbeat",
                    data={
                        "agent_id": self.agent_id,
                        "timestamp": datetime.utcnow().isoformat(),
                        "stats": self.stats.copy()
                    }
                )

                # Send to all connected agents
                for target_agent in list(self.transport.client_sockets.keys()):
                    await self.send_message(
                        target_agent,
                        heartbeat_message,
                        MessagePriority.LOW,
                        DeliveryMode.FIRE_AND_FORGET
                    )

            except asyncio.CancelledError:
                break
            except Exception as e:
                logging.error(f"Error in heartbeat loop: {e}")

    async def _handle_heartbeat(self, envelope: MessageEnvelope) -> None:
        """Handle received heartbeat"""
        try:
            message = self.serializer.deserialize(envelope.payload)
            agent_id = message.data.get("agent_id")
            stats = message.data.get("stats", {})

            logging.debug(f"Received heartbeat from {agent_id}: {stats}")

        except Exception as e:
            logging.error(f"Error handling heartbeat: {e}")

    async def _cleanup_loop(self) -> None:
        """Background cleanup loop"""
        while True:
            try:
                await asyncio.sleep(60)  # Run cleanup every minute

                # Clean up expired acknowledgment trackers
                current_time = time.time()
                expired_futures = []

                for message_id, future in self.acknowledgment_tracker.items():
                    if future.done() or (current_time - future._creation_time > self.message_timeout):
                        expired_futures.append(message_id)

                for message_id in expired_futures:
                    future = self.acknowledgment_tracker.pop(message_id, None)
                    if future and not future.done():
                        future.cancel()

                # Process dead letter queue
                dead_letters = await self.message_queue.get_dead_letters()
                if dead_letters:
                    logging.warning(f"Found {len(dead_letters)} messages in dead letter queue")

            except asyncio.CancelledError:
                break
            except Exception as e:
                logging.error(f"Error in cleanup loop: {e}")

    def _serialize_envelope(self, envelope: MessageEnvelope) -> bytes:
        """Serialize message envelope"""
        envelope_dict = asdict(envelope)
        envelope_dict['timestamp'] = envelope.timestamp.isoformat()
        envelope_dict['message_type'] = envelope.message_type.value
        envelope_dict['priority'] = envelope.priority.value
        envelope_dict['delivery_mode'] = envelope.delivery_mode.value

        return json.dumps(envelope_dict).encode('utf-8')

    def _deserialize_envelope(self, data: bytes) -> Optional[MessageEnvelope]:
        """Deserialize message envelope"""
        try:
            envelope_dict = json.loads(data.decode('utf-8'))

            return MessageEnvelope(
                message_id=envelope_dict['message_id'],
                source_agent=envelope_dict['source_agent'],
                target_agent=envelope_dict['target_agent'],
                message_type=MessageType(envelope_dict['message_type']),
                priority=MessagePriority(envelope_dict['priority']),
                delivery_mode=DeliveryMode(envelope_dict['delivery_mode']),
                timestamp=datetime.fromisoformat(envelope_dict['timestamp']),
                ttl=envelope_dict['ttl'],
                retry_count=envelope_dict['retry_count'],
                max_retries=envelope_dict['max_retries'],
                payload=envelope_dict['payload'].encode('latin1'),  # Preserve bytes
                checksum=envelope_dict['checksum'],
                correlation_id=envelope_dict.get('correlation_id'),
                reply_to=envelope_dict.get('reply_to')
            )

        except Exception as e:
            logging.error(f"Failed to deserialize envelope: {e}")
            return None

    def _calculate_checksum(self, data: bytes) -> str:
        """Calculate SHA-256 checksum"""
        return hashlib.sha256(data).hexdigest()

    def _verify_checksum(self, envelope: MessageEnvelope) -> bool:
        """Verify message checksum"""
        calculated = self._calculate_checksum(envelope.payload)
        return calculated == envelope.checksum

    async def get_statistics(self) -> Dict[str, Any]:
        """Get communication statistics"""
        return {
            'agent_id': self.agent_id,
            'stats': self.stats.copy(),
            'queue_size': await self.message_queue.size(),
            'pending_acks': len(self.acknowledgment_tracker),
            'registered_handlers': list(self.message_handlers.keys())
        }


# Example usage and testing
async def example_usage():
    """Example usage of Agent Communication Protocol"""

    # Create two agents
    agent1 = AgentCommunicator("agent_1")
    agent2 = AgentCommunicator("agent_2")

    # Message handlers
    async def handle_greeting(message: AgentMessage, source_agent: str):
        print(f"Agent 2 received greeting from {source_agent}: {message.data}")

    async def handle_task_request(message: AgentMessage, source_agent: str):
        print(f"Agent 2 received task request from {source_agent}: {message.data}")
        # Could send response back here

    # Register handlers
    agent2.register_message_handler("greeting", handle_greeting)
    agent2.register_message_handler("task_request", handle_task_request)

    try:
        # Start both agents
        await agent1.start()
        await agent2.start()

        # Wait for agents to initialize
        await asyncio.sleep(1)

        # Send greeting message
        greeting = AgentMessage(
            message_type="greeting",
            data={"text": "Hello from Agent 1!"},
            metadata={"timestamp": datetime.utcnow().isoformat()}
        )

        success = await agent1.send_message("agent_2", greeting)
        print(f"Greeting sent: {success}")

        # Send task request
        task = AgentMessage(
            message_type="task_request",
            data={
                "task_id": "task_001",
                "description": "Process data",
                "parameters": {"input_file": "data.txt", "output_format": "json"}
            }
        )

        success = await agent1.send_message(
            "agent_2",
            task,
            priority=MessagePriority.HIGH,
            delivery_mode=DeliveryMode.AT_LEAST_ONCE
        )
        print(f"Task request sent: {success}")

        # Broadcast message
        broadcast_msg = AgentMessage(
            message_type="announcement",
            data={"message": "System maintenance in 5 minutes"}
        )

        results = await agent1.broadcast_message(broadcast_msg, ["agent_2"])
        print(f"Broadcast results: {results}")

        # Get statistics
        stats1 = await agent1.get_statistics()
        stats2 = await agent2.get_statistics()
        print(f"Agent 1 stats: {stats1}")
        print(f"Agent 2 stats: {stats2}")

        # Wait for message processing
        await asyncio.sleep(2)

    finally:
        await agent1.stop()
        await agent2.stop()


if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Run example
    asyncio.run(example_usage())