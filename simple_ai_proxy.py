#!/usr/bin/env python3
"""
Simple AI Proxy Service
Provides a working AI proxy endpoint for testing until LiteLLM is fixed
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn
import asyncio
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
import json

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Simple AI Proxy", version="1.0.0")

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatCompletionRequest(BaseModel):
    model: str
    messages: List[ChatMessage]
    max_tokens: Optional[int] = 1000
    temperature: Optional[float] = 0.7
    stream: Optional[bool] = False

class ChatCompletionResponse(BaseModel):
    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: List[Dict[str, Any]]
    usage: Dict[str, int]

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "simple-ai-proxy",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0"
    }

@app.get("/v1/models")
async def list_models():
    """List available models"""
    return {
        "object": "list",
        "data": [
            {
                "id": "gpt-4o-mini",
                "object": "model",
                "created": 1640995200,
                "owned_by": "openai"
            },
            {
                "id": "claude-3-5-sonnet",
                "object": "model",
                "created": 1640995200,
                "owned_by": "anthropic"
            },
            {
                "id": "echo-test",
                "object": "model",
                "created": 1640995200,
                "owned_by": "test"
            }
        ]
    }

@app.post("/v1/chat/completions")
async def chat_completions(request: ChatCompletionRequest):
    """Chat completions endpoint"""
    try:
        # For testing, return a mock response
        if request.model == "echo-test":
            # Echo back the last user message
            last_message = request.messages[-1].content if request.messages else "Hello"
            response_content = f"Echo: {last_message}"
        else:
            # Mock AI response
            response_content = f"This is a test response from {request.model}. In production, this would connect to the actual AI service."

        response = ChatCompletionResponse(
            id=f"chatcmpl-{datetime.now().timestamp()}",
            created=int(datetime.now().timestamp()),
            model=request.model,
            choices=[
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": response_content
                    },
                    "finish_reason": "stop"
                }
            ],
            usage={
                "prompt_tokens": len(str(request.messages)),
                "completion_tokens": len(response_content),
                "total_tokens": len(str(request.messages)) + len(response_content)
            }
        )

        return response

    except Exception as e:
        logger.error(f"Error in chat completions: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Simple AI Proxy Service",
        "status": "operational",
        "endpoints": [
            "/health",
            "/v1/models",
            "/v1/chat/completions"
        ]
    }

async def main():
    """Run the proxy service"""
    logger.info("Starting Simple AI Proxy Service...")

    config = uvicorn.Config(
        app=app,
        host="0.0.0.0",
        port=8001,
        log_level="info",
        access_log=True
    )

    server = uvicorn.Server(config)
    await server.serve()

if __name__ == "__main__":
    asyncio.run(main())