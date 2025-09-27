"""
Module: mcp_protocol_server
Purpose: Implement MCP server compliant with Anthropic's Model Context Protocol specification
Responsibilities: Protocol negotiation, resource management, tool registration, streaming communication
Key Dependencies: jsonrpc>=2.0.0, websockets>=12.0, pydantic>=2.8.0
Interfaces: MCPServer class with register_tool(), inject_resource(), handle_request() methods
Invariants: All messages must conform to JSON-RPC 2.0, tool schemas must be valid JSON Schema
Assumptions: WebSocket transport available, clients implement MCP v1.0 specification
Known Limitations: Maximum 1000 concurrent connections, 10MB message size limit
"""

import asyncio
import json
import logging
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Callable, Union, AsyncGenerator
from dataclasses import dataclass, asdict
from enum import Enum
import traceback

# JSON-RPC and WebSocket dependencies
try:
    import websockets
    from websockets.server import WebSocketServerProtocol, serve
    from pydantic import BaseModel, Field, ValidationError
    import jsonschema
except ImportError as e:
    logging.error(f"Required dependencies not available: {e}")
    raise ImportError("Install websockets>=12.0, pydantic>=2.8.0, jsonschema>=4.0.0")

# Additional dependencies
import weakref
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager


class MCPMessageType(Enum):
    """MCP message types"""
    REQUEST = "request"
    RESPONSE = "response"
    NOTIFICATION = "notification"
    ERROR = "error"


class MCPCapability(Enum):
    """MCP server capabilities"""
    RESOURCES = "resources"
    TOOLS = "tools"
    PROMPTS = "prompts"
    COMPLETION = "completion"
    LOGGING = "logging"
    PROGRESS = "progress"


@dataclass
class MCPVersion:
    """MCP protocol version"""
    major: int = 1
    minor: int = 0
    patch: int = 0

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"


class MCPError(Exception):
    """MCP protocol error"""
    def __init__(self, code: int, message: str, data: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data or {}


# JSON-RPC 2.0 Error Codes
class JSONRPCErrorCode:
    PARSE_ERROR = -32700
    INVALID_REQUEST = -32600
    METHOD_NOT_FOUND = -32601
    INVALID_PARAMS = -32602
    INTERNAL_ERROR = -32603


# MCP-specific Error Codes
class MCPErrorCode:
    RESOURCE_NOT_FOUND = -32000
    TOOL_NOT_FOUND = -32001
    INVALID_TOOL_CALL = -32002
    RESOURCE_ACCESS_DENIED = -32003
    CAPABILITY_NOT_SUPPORTED = -32004


class MCPRequest(BaseModel):
    """MCP request message"""
    jsonrpc: str = "2.0"
    id: Union[str, int, None] = None
    method: str
    params: Optional[Dict[str, Any]] = None


class MCPResponse(BaseModel):
    """MCP response message"""
    jsonrpc: str = "2.0"
    id: Union[str, int, None]
    result: Optional[Any] = None
    error: Optional[Dict[str, Any]] = None


class MCPNotification(BaseModel):
    """MCP notification message"""
    jsonrpc: str = "2.0"
    method: str
    params: Optional[Dict[str, Any]] = None


class ResourceDefinition(BaseModel):
    """Resource definition"""
    uri: str
    name: str
    description: Optional[str] = None
    mimeType: Optional[str] = None
    annotations: Optional[Dict[str, Any]] = None


class ToolDefinition(BaseModel):
    """Tool definition"""
    name: str
    description: str
    inputSchema: Dict[str, Any]
    outputSchema: Optional[Dict[str, Any]] = None


class PromptDefinition(BaseModel):
    """Prompt definition"""
    name: str
    description: str
    arguments: Optional[List[Dict[str, Any]]] = None


@dataclass
class ClientSession:
    """Client session information"""
    session_id: str
    websocket: WebSocketServerProtocol
    capabilities: List[MCPCapability]
    connected_at: datetime
    last_activity: datetime
    metadata: Dict[str, Any]


class ResourceManager:
    """Manages MCP resources with URI-based access"""

    def __init__(self):
        self.resources: Dict[str, ResourceDefinition] = {}
        self.resource_handlers: Dict[str, Callable] = {}
        self.access_controls: Dict[str, List[str]] = {}

    def register_resource(
        self,
        uri: str,
        name: str,
        handler: Callable,
        description: Optional[str] = None,
        mime_type: Optional[str] = None,
        access_controls: Optional[List[str]] = None
    ) -> None:
        """Register a new resource"""

        # Validate URI format
        if not uri.startswith(('file://', 'http://', 'https://', 'mcp://')):
            raise ValueError(f"Invalid URI scheme: {uri}")

        resource = ResourceDefinition(
            uri=uri,
            name=name,
            description=description,
            mimeType=mime_type
        )

        self.resources[uri] = resource
        self.resource_handlers[uri] = handler
        if access_controls:
            self.access_controls[uri] = access_controls

        logging.info(f"Registered resource: {name} at {uri}")

    async def list_resources(self) -> List[ResourceDefinition]:
        """List all available resources"""
        return list(self.resources.values())

    async def read_resource(
        self,
        uri: str,
        session: ClientSession
    ) -> Dict[str, Any]:
        """Read resource content"""

        if uri not in self.resources:
            raise MCPError(
                MCPErrorCode.RESOURCE_NOT_FOUND,
                f"Resource not found: {uri}"
            )

        # Check access controls
        if uri in self.access_controls:
            allowed_capabilities = self.access_controls[uri]
            if not any(cap in session.capabilities for cap in allowed_capabilities):
                raise MCPError(
                    MCPErrorCode.RESOURCE_ACCESS_DENIED,
                    f"Access denied to resource: {uri}"
                )

        # Execute resource handler
        handler = self.resource_handlers[uri]
        try:
            content = await self._execute_handler(handler, {"uri": uri, "session": session})

            return {
                "uri": uri,
                "mimeType": self.resources[uri].mimeType,
                "content": content
            }

        except Exception as e:
            logging.error(f"Resource handler error for {uri}: {e}")
            raise MCPError(
                JSONRPCErrorCode.INTERNAL_ERROR,
                f"Failed to read resource: {str(e)}"
            )

    async def _execute_handler(self, handler: Callable, context: Dict[str, Any]) -> Any:
        """Execute resource handler with proper async/sync handling"""
        if asyncio.iscoroutinefunction(handler):
            return await handler(context)
        else:
            # Run sync handler in thread pool
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, handler, context)


class ToolManager:
    """Manages MCP tools with JSON Schema validation"""

    def __init__(self):
        self.tools: Dict[str, ToolDefinition] = {}
        self.tool_handlers: Dict[str, Callable] = {}
        self.tool_schemas: Dict[str, Dict[str, Any]] = {}

    def register_tool(
        self,
        name: str,
        description: str,
        input_schema: Dict[str, Any],
        handler: Callable,
        output_schema: Optional[Dict[str, Any]] = None
    ) -> None:
        """Register a new tool"""

        # Validate input schema
        try:
            jsonschema.Draft7Validator.check_schema(input_schema)
        except jsonschema.SchemaError as e:
            raise ValueError(f"Invalid input schema for tool {name}: {e}")

        tool = ToolDefinition(
            name=name,
            description=description,
            inputSchema=input_schema,
            outputSchema=output_schema
        )

        self.tools[name] = tool
        self.tool_handlers[name] = handler
        self.tool_schemas[name] = input_schema

        logging.info(f"Registered tool: {name}")

    async def list_tools(self) -> List[ToolDefinition]:
        """List all available tools"""
        return list(self.tools.values())

    async def call_tool(
        self,
        name: str,
        arguments: Dict[str, Any],
        session: ClientSession
    ) -> Dict[str, Any]:
        """Call a tool with argument validation"""

        if name not in self.tools:
            raise MCPError(
                MCPErrorCode.TOOL_NOT_FOUND,
                f"Tool not found: {name}"
            )

        # Validate arguments against schema
        try:
            jsonschema.validate(arguments, self.tool_schemas[name])
        except jsonschema.ValidationError as e:
            raise MCPError(
                MCPErrorCode.INVALID_TOOL_CALL,
                f"Invalid arguments for tool {name}: {e.message}"
            )

        # Execute tool handler
        handler = self.tool_handlers[name]
        try:
            context = {
                "name": name,
                "arguments": arguments,
                "session": session
            }

            result = await self._execute_handler(handler, context)

            return {
                "toolResult": result,
                "isError": False
            }

        except Exception as e:
            logging.error(f"Tool execution error for {name}: {e}")
            return {
                "toolResult": str(e),
                "isError": True
            }

    async def _execute_handler(self, handler: Callable, context: Dict[str, Any]) -> Any:
        """Execute tool handler with proper async/sync handling"""
        if asyncio.iscoroutinefunction(handler):
            return await handler(context)
        else:
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, handler, context)


class PromptManager:
    """Manages MCP prompts with dynamic generation"""

    def __init__(self):
        self.prompts: Dict[str, PromptDefinition] = {}
        self.prompt_handlers: Dict[str, Callable] = {}

    def register_prompt(
        self,
        name: str,
        description: str,
        handler: Callable,
        arguments: Optional[List[Dict[str, Any]]] = None
    ) -> None:
        """Register a new prompt"""

        prompt = PromptDefinition(
            name=name,
            description=description,
            arguments=arguments or []
        )

        self.prompts[name] = prompt
        self.prompt_handlers[name] = handler

        logging.info(f"Registered prompt: {name}")

    async def list_prompts(self) -> List[PromptDefinition]:
        """List all available prompts"""
        return list(self.prompts.values())

    async def get_prompt(
        self,
        name: str,
        arguments: Optional[Dict[str, Any]] = None,
        session: ClientSession = None
    ) -> Dict[str, Any]:
        """Get prompt with dynamic generation"""

        if name not in self.prompts:
            raise MCPError(
                MCPErrorCode.RESOURCE_NOT_FOUND,
                f"Prompt not found: {name}"
            )

        handler = self.prompt_handlers[name]
        try:
            context = {
                "name": name,
                "arguments": arguments or {},
                "session": session
            }

            result = await self._execute_handler(handler, context)

            return {
                "description": self.prompts[name].description,
                "messages": result if isinstance(result, list) else [result]
            }

        except Exception as e:
            logging.error(f"Prompt generation error for {name}: {e}")
            raise MCPError(
                JSONRPCErrorCode.INTERNAL_ERROR,
                f"Failed to generate prompt: {str(e)}"
            )

    async def _execute_handler(self, handler: Callable, context: Dict[str, Any]) -> Any:
        """Execute prompt handler with proper async/sync handling"""
        if asyncio.iscoroutinefunction(handler):
            return await handler(context)
        else:
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, handler, context)


class ConnectionManager:
    """Manages WebSocket connections and sessions"""

    def __init__(self, max_connections: int = 1000):
        self.max_connections = max_connections
        self.sessions: Dict[str, ClientSession] = {}
        self.websocket_to_session: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()
        self.connection_count = 0

    async def create_session(
        self,
        websocket: WebSocketServerProtocol,
        capabilities: List[MCPCapability],
        metadata: Optional[Dict[str, Any]] = None
    ) -> ClientSession:
        """Create new client session"""

        if self.connection_count >= self.max_connections:
            raise MCPError(
                JSONRPCErrorCode.INTERNAL_ERROR,
                "Maximum connections exceeded"
            )

        session_id = str(uuid.uuid4())
        session = ClientSession(
            session_id=session_id,
            websocket=websocket,
            capabilities=capabilities,
            connected_at=datetime.utcnow(),
            last_activity=datetime.utcnow(),
            metadata=metadata or {}
        )

        self.sessions[session_id] = session
        self.websocket_to_session[websocket] = session
        self.connection_count += 1

        logging.info(f"Created session {session_id} with capabilities: {[c.value for c in capabilities]}")
        return session

    async def remove_session(self, session_id: str) -> None:
        """Remove client session"""
        if session_id in self.sessions:
            session = self.sessions[session_id]
            del self.sessions[session_id]

            if session.websocket in self.websocket_to_session:
                del self.websocket_to_session[session.websocket]

            self.connection_count -= 1
            logging.info(f"Removed session {session_id}")

    def get_session_by_websocket(self, websocket: WebSocketServerProtocol) -> Optional[ClientSession]:
        """Get session by WebSocket connection"""
        return self.websocket_to_session.get(websocket)

    def update_activity(self, session_id: str) -> None:
        """Update session last activity"""
        if session_id in self.sessions:
            self.sessions[session_id].last_activity = datetime.utcnow()


class MCPProtocolHandler:
    """Handles MCP protocol messages and routing"""

    def __init__(
        self,
        resource_manager: ResourceManager,
        tool_manager: ToolManager,
        prompt_manager: PromptManager,
        connection_manager: ConnectionManager
    ):
        self.resource_manager = resource_manager
        self.tool_manager = tool_manager
        self.prompt_manager = prompt_manager
        self.connection_manager = connection_manager

        # Method handlers
        self.handlers = {
            'initialize': self.handle_initialize,
            'resources/list': self.handle_resources_list,
            'resources/read': self.handle_resources_read,
            'tools/list': self.handle_tools_list,
            'tools/call': self.handle_tools_call,
            'prompts/list': self.handle_prompts_list,
            'prompts/get': self.handle_prompts_get,
            'completion/complete': self.handle_completion,
            'logging/setLevel': self.handle_logging_set_level,
            'ping': self.handle_ping
        }

    async def handle_message(
        self,
        message: Dict[str, Any],
        websocket: WebSocketServerProtocol
    ) -> Optional[Dict[str, Any]]:
        """Handle incoming MCP message"""

        try:
            # Validate JSON-RPC 2.0 structure
            if not self._validate_jsonrpc(message):
                return self._error_response(
                    message.get('id'),
                    JSONRPCErrorCode.INVALID_REQUEST,
                    "Invalid JSON-RPC 2.0 message"
                )

            # Get session
            session = self.connection_manager.get_session_by_websocket(websocket)
            if not session and message.get('method') != 'initialize':
                return self._error_response(
                    message.get('id'),
                    JSONRPCErrorCode.INVALID_REQUEST,
                    "Session not initialized"
                )

            # Update activity
            if session:
                self.connection_manager.update_activity(session.session_id)

            # Route to appropriate handler
            method = message.get('method')
            params = message.get('params', {})

            if method not in self.handlers:
                return self._error_response(
                    message.get('id'),
                    JSONRPCErrorCode.METHOD_NOT_FOUND,
                    f"Method not found: {method}"
                )

            handler = self.handlers[method]
            try:
                result = await handler(params, session, websocket)

                # Return response for requests (not notifications)
                if 'id' in message:
                    return self._success_response(message['id'], result)

                return None  # Notifications don't get responses

            except MCPError as e:
                return self._error_response(
                    message.get('id'),
                    e.code,
                    e.message,
                    e.data
                )
            except Exception as e:
                logging.error(f"Handler error for {method}: {e}")
                logging.error(traceback.format_exc())
                return self._error_response(
                    message.get('id'),
                    JSONRPCErrorCode.INTERNAL_ERROR,
                    str(e)
                )

        except Exception as e:
            logging.error(f"Message handling error: {e}")
            return self._error_response(
                None,
                JSONRPCErrorCode.PARSE_ERROR,
                "Parse error"
            )

    async def handle_initialize(
        self,
        params: Dict[str, Any],
        session: Optional[ClientSession],
        websocket: WebSocketServerProtocol
    ) -> Dict[str, Any]:
        """Handle initialization request"""

        # Extract client info
        client_info = params.get('clientInfo', {})
        capabilities = params.get('capabilities', {})

        # Convert capability names to enums
        supported_capabilities = []
        for cap_name in capabilities:
            try:
                capability = MCPCapability(cap_name)
                supported_capabilities.append(capability)
            except ValueError:
                logging.warning(f"Unknown capability: {cap_name}")

        # Create session
        session = await self.connection_manager.create_session(
            websocket,
            supported_capabilities,
            client_info
        )

        # Return server capabilities
        server_capabilities = {
            'resources': True,
            'tools': True,
            'prompts': True,
            'completion': False,  # Would need LLM integration
            'logging': True
        }

        return {
            'protocolVersion': str(MCPVersion()),
            'capabilities': server_capabilities,
            'serverInfo': {
                'name': 'AI Orchestration MCP Server',
                'version': '1.0.0'
            }
        }

    async def handle_resources_list(
        self,
        params: Dict[str, Any],
        session: ClientSession,
        websocket: WebSocketServerProtocol
    ) -> Dict[str, Any]:
        """Handle resources list request"""

        if MCPCapability.RESOURCES not in session.capabilities:
            raise MCPError(
                MCPErrorCode.CAPABILITY_NOT_SUPPORTED,
                "Resources capability not supported"
            )

        resources = await self.resource_manager.list_resources()
        return {
            'resources': [asdict(resource) for resource in resources]
        }

    async def handle_resources_read(
        self,
        params: Dict[str, Any],
        session: ClientSession,
        websocket: WebSocketServerProtocol
    ) -> Dict[str, Any]:
        """Handle resource read request"""

        if MCPCapability.RESOURCES not in session.capabilities:
            raise MCPError(
                MCPErrorCode.CAPABILITY_NOT_SUPPORTED,
                "Resources capability not supported"
            )

        uri = params.get('uri')
        if not uri:
            raise MCPError(
                JSONRPCErrorCode.INVALID_PARAMS,
                "Missing required parameter: uri"
            )

        content = await self.resource_manager.read_resource(uri, session)
        return {'contents': [content]}

    async def handle_tools_list(
        self,
        params: Dict[str, Any],
        session: ClientSession,
        websocket: WebSocketServerProtocol
    ) -> Dict[str, Any]:
        """Handle tools list request"""

        if MCPCapability.TOOLS not in session.capabilities:
            raise MCPError(
                MCPErrorCode.CAPABILITY_NOT_SUPPORTED,
                "Tools capability not supported"
            )

        tools = await self.tool_manager.list_tools()
        return {
            'tools': [asdict(tool) for tool in tools]
        }

    async def handle_tools_call(
        self,
        params: Dict[str, Any],
        session: ClientSession,
        websocket: WebSocketServerProtocol
    ) -> Dict[str, Any]:
        """Handle tool call request"""

        if MCPCapability.TOOLS not in session.capabilities:
            raise MCPError(
                MCPErrorCode.CAPABILITY_NOT_SUPPORTED,
                "Tools capability not supported"
            )

        name = params.get('name')
        arguments = params.get('arguments', {})

        if not name:
            raise MCPError(
                JSONRPCErrorCode.INVALID_PARAMS,
                "Missing required parameter: name"
            )

        result = await self.tool_manager.call_tool(name, arguments, session)
        return result

    async def handle_prompts_list(
        self,
        params: Dict[str, Any],
        session: ClientSession,
        websocket: WebSocketServerProtocol
    ) -> Dict[str, Any]:
        """Handle prompts list request"""

        if MCPCapability.PROMPTS not in session.capabilities:
            raise MCPError(
                MCPErrorCode.CAPABILITY_NOT_SUPPORTED,
                "Prompts capability not supported"
            )

        prompts = await self.prompt_manager.list_prompts()
        return {
            'prompts': [asdict(prompt) for prompt in prompts]
        }

    async def handle_prompts_get(
        self,
        params: Dict[str, Any],
        session: ClientSession,
        websocket: WebSocketServerProtocol
    ) -> Dict[str, Any]:
        """Handle prompt get request"""

        if MCPCapability.PROMPTS not in session.capabilities:
            raise MCPError(
                MCPErrorCode.CAPABILITY_NOT_SUPPORTED,
                "Prompts capability not supported"
            )

        name = params.get('name')
        arguments = params.get('arguments', {})

        if not name:
            raise MCPError(
                JSONRPCErrorCode.INVALID_PARAMS,
                "Missing required parameter: name"
            )

        result = await self.prompt_manager.get_prompt(name, arguments, session)
        return result

    async def handle_completion(
        self,
        params: Dict[str, Any],
        session: ClientSession,
        websocket: WebSocketServerProtocol
    ) -> Dict[str, Any]:
        """Handle completion request"""

        # This would integrate with LLM services
        raise MCPError(
            MCPErrorCode.CAPABILITY_NOT_SUPPORTED,
            "Completion capability not implemented"
        )

    async def handle_logging_set_level(
        self,
        params: Dict[str, Any],
        session: ClientSession,
        websocket: WebSocketServerProtocol
    ) -> Dict[str, Any]:
        """Handle logging level set request"""

        level = params.get('level', 'INFO')
        logging.getLogger().setLevel(getattr(logging, level.upper(), logging.INFO))

        return {'success': True}

    async def handle_ping(
        self,
        params: Dict[str, Any],
        session: ClientSession,
        websocket: WebSocketServerProtocol
    ) -> Dict[str, Any]:
        """Handle ping request"""

        return {'pong': True, 'timestamp': datetime.utcnow().isoformat()}

    def _validate_jsonrpc(self, message: Dict[str, Any]) -> bool:
        """Validate JSON-RPC 2.0 message structure"""
        if not isinstance(message, dict):
            return False

        if message.get('jsonrpc') != '2.0':
            return False

        if 'method' not in message:
            return False

        return True

    def _success_response(self, request_id: Union[str, int, None], result: Any) -> Dict[str, Any]:
        """Create success response"""
        return {
            'jsonrpc': '2.0',
            'id': request_id,
            'result': result
        }

    def _error_response(
        self,
        request_id: Union[str, int, None],
        code: int,
        message: str,
        data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Create error response"""
        error = {
            'code': code,
            'message': message
        }
        if data:
            error['data'] = data

        return {
            'jsonrpc': '2.0',
            'id': request_id,
            'error': error
        }


class MCPServer:
    """Main MCP server implementation"""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 8765,
        max_connections: int = 1000,
        max_message_size: int = 10 * 1024 * 1024  # 10MB
    ):
        self.host = host
        self.port = port
        self.max_message_size = max_message_size

        # Component managers
        self.resource_manager = ResourceManager()
        self.tool_manager = ToolManager()
        self.prompt_manager = PromptManager()
        self.connection_manager = ConnectionManager(max_connections)

        # Protocol handler
        self.protocol_handler = MCPProtocolHandler(
            self.resource_manager,
            self.tool_manager,
            self.prompt_manager,
            self.connection_manager
        )

        # Server state
        self.server = None
        self.running = False

    async def start(self) -> None:
        """Start MCP server"""
        self.server = await serve(
            self._handle_connection,
            self.host,
            self.port,
            max_size=self.max_message_size,
            ping_interval=30,
            ping_timeout=10
        )

        self.running = True
        logging.info(f"MCP Server started on {self.host}:{self.port}")

    async def stop(self) -> None:
        """Stop MCP server"""
        if self.server:
            self.server.close()
            await self.server.wait_closed()

        self.running = False
        logging.info("MCP Server stopped")

    async def _handle_connection(self, websocket: WebSocketServerProtocol, path: str) -> None:
        """Handle WebSocket connection"""
        session = None

        try:
            logging.info(f"New connection from {websocket.remote_address}")

            async for message in websocket:
                try:
                    # Parse JSON message
                    data = json.loads(message)

                    # Handle message
                    response = await self.protocol_handler.handle_message(data, websocket)

                    # Send response if needed
                    if response:
                        await websocket.send(json.dumps(response))

                except json.JSONDecodeError:
                    error_response = {
                        'jsonrpc': '2.0',
                        'id': None,
                        'error': {
                            'code': JSONRPCErrorCode.PARSE_ERROR,
                            'message': 'Parse error'
                        }
                    }
                    await websocket.send(json.dumps(error_response))

                except Exception as e:
                    logging.error(f"Message handling error: {e}")
                    error_response = {
                        'jsonrpc': '2.0',
                        'id': None,
                        'error': {
                            'code': JSONRPCErrorCode.INTERNAL_ERROR,
                            'message': str(e)
                        }
                    }
                    await websocket.send(json.dumps(error_response))

        except websockets.exceptions.ConnectionClosed:
            logging.info(f"Connection closed: {websocket.remote_address}")
        except Exception as e:
            logging.error(f"Connection error: {e}")
        finally:
            # Clean up session
            session = self.connection_manager.get_session_by_websocket(websocket)
            if session:
                await self.connection_manager.remove_session(session.session_id)

    # Public API methods
    def register_resource(
        self,
        uri: str,
        name: str,
        handler: Callable,
        description: Optional[str] = None,
        mime_type: Optional[str] = None,
        access_controls: Optional[List[str]] = None
    ) -> None:
        """Register a resource"""
        self.resource_manager.register_resource(
            uri, name, handler, description, mime_type, access_controls
        )

    def register_tool(
        self,
        name: str,
        description: str,
        input_schema: Dict[str, Any],
        handler: Callable,
        output_schema: Optional[Dict[str, Any]] = None
    ) -> None:
        """Register a tool"""
        self.tool_manager.register_tool(
            name, description, input_schema, handler, output_schema
        )

    def register_prompt(
        self,
        name: str,
        description: str,
        handler: Callable,
        arguments: Optional[List[Dict[str, Any]]] = None
    ) -> None:
        """Register a prompt"""
        self.prompt_manager.register_prompt(name, description, handler, arguments)

    async def send_notification(
        self,
        method: str,
        params: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None
    ) -> None:
        """Send notification to client(s)"""
        notification = {
            'jsonrpc': '2.0',
            'method': method,
            'params': params or {}
        }

        if session_id:
            # Send to specific session
            if session_id in self.connection_manager.sessions:
                session = self.connection_manager.sessions[session_id]
                await session.websocket.send(json.dumps(notification))
        else:
            # Broadcast to all sessions
            for session in self.connection_manager.sessions.values():
                try:
                    await session.websocket.send(json.dumps(notification))
                except Exception as e:
                    logging.error(f"Failed to send notification to {session.session_id}: {e}")

    async def get_server_info(self) -> Dict[str, Any]:
        """Get server status and statistics"""
        return {
            'running': self.running,
            'host': self.host,
            'port': self.port,
            'active_connections': self.connection_manager.connection_count,
            'max_connections': self.connection_manager.max_connections,
            'registered_resources': len(self.resource_manager.resources),
            'registered_tools': len(self.tool_manager.tools),
            'registered_prompts': len(self.prompt_manager.prompts)
        }


# Example usage and testing
async def example_usage():
    """Example usage of MCP Server"""

    # Create server
    server = MCPServer(host="localhost", port=8765)

    # Register example resource
    async def get_system_info(context):
        return {
            'timestamp': datetime.utcnow().isoformat(),
            'session_id': context['session'].session_id,
            'system': 'AI Orchestration Platform'
        }

    server.register_resource(
        uri="mcp://system/info",
        name="System Information",
        handler=get_system_info,
        description="Get current system information",
        mime_type="application/json"
    )

    # Register example tool
    async def calculate_sum(context):
        args = context['arguments']
        a = args.get('a', 0)
        b = args.get('b', 0)
        return {'result': a + b}

    server.register_tool(
        name="calculate_sum",
        description="Calculate the sum of two numbers",
        input_schema={
            "type": "object",
            "properties": {
                "a": {"type": "number"},
                "b": {"type": "number"}
            },
            "required": ["a", "b"]
        },
        handler=calculate_sum
    )

    # Register example prompt
    async def generate_greeting(context):
        args = context['arguments']
        name = args.get('name', 'User')
        return {
            'role': 'assistant',
            'content': f"Hello {name}! How can I help you today?"
        }

    server.register_prompt(
        name="greeting",
        description="Generate a personalized greeting",
        handler=generate_greeting,
        arguments=[
            {'name': 'name', 'type': 'string', 'description': 'The name to greet'}
        ]
    )

    try:
        # Start server
        await server.start()

        # Get server info
        info = await server.get_server_info()
        print(f"MCP Server info: {info}")

        # Keep server running
        print("MCP Server running... Press Ctrl+C to stop")
        while server.running:
            await asyncio.sleep(1)

    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        await server.stop()


if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Run example
    asyncio.run(example_usage())