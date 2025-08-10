import httpx
import asyncio
from abc import ABC, abstractmethod
from typing import Dict, Any, AsyncGenerator, Optional
import json
import openai
from app.config import get_settings

settings = get_settings()


class AIProvider(ABC):
    """Abstract base class for AI providers"""
    
    @abstractmethod
    async def execute(self, model_id: str, inputs: Dict[str, Any], **kwargs) -> AsyncGenerator[Dict[str, Any], None]:
        """Execute model and yield results"""
        pass


class ReplicateProvider(AIProvider):
    """Replicate API provider"""
    
    def __init__(self):
        self.api_token = settings.replicate_api_token
        self.base_url = "https://api.replicate.com/v1"
    
    async def execute(self, model_id: str, inputs: Dict[str, Any], **kwargs) -> AsyncGenerator[Dict[str, Any], None]:
        """Execute Replicate model"""
        headers = {
            "Authorization": f"Token {self.api_token}",
            "Content-Type": "application/json"
        }
        
        # Start prediction
        prediction_data = {
            "version": model_id,
            "input": inputs
        }
        
        async with httpx.AsyncClient() as client:
            # Create prediction
            response = await client.post(
                f"{self.base_url}/predictions",
                headers=headers,
                json=prediction_data
            )
            
            if response.status_code != 201:
                yield {"type": "error", "message": f"Failed to start prediction: {response.text}"}
                return
            
            prediction = response.json()
            prediction_id = prediction["id"]
            
            yield {"type": "log", "level": "info", "message": f"Started prediction {prediction_id}"}
            
            # Poll for results
            while True:
                response = await client.get(
                    f"{self.base_url}/predictions/{prediction_id}",
                    headers=headers
                )
                
                if response.status_code != 200:
                    yield {"type": "error", "message": f"Failed to get prediction status: {response.text}"}
                    return
                
                prediction = response.json()
                status = prediction["status"]
                
                yield {"type": "status", "status": status}
                
                if status == "succeeded":
                    yield {"type": "log", "level": "info", "message": "Prediction completed successfully"}
                    yield {"type": "output", "data": prediction["output"]}
                    break
                elif status == "failed":
                    error_msg = prediction.get("error", "Unknown error")
                    yield {"type": "error", "message": f"Prediction failed: {error_msg}"}
                    break
                elif status == "canceled":
                    yield {"type": "error", "message": "Prediction was canceled"}
                    break
                
                # Wait before polling again
                await asyncio.sleep(1)


class OpenAIProvider(AIProvider):
    """OpenAI API provider"""
    
    def __init__(self):
        openai.api_key = settings.openai_api_key
    
    async def execute(self, model_id: str, inputs: Dict[str, Any], **kwargs) -> AsyncGenerator[Dict[str, Any], None]:
        """Execute OpenAI model"""
        try:
            yield {"type": "log", "level": "info", "message": f"Starting OpenAI {model_id} execution"}
            
            # Handle different OpenAI models
            if model_id.startswith("gpt"):
                # Chat completion
                messages = inputs.get("messages", [{"role": "user", "content": inputs.get("prompt", "")}])
                
                response = await openai.ChatCompletion.acreate(
                    model=model_id,
                    messages=messages,
                    temperature=inputs.get("temperature", 0.7),
                    max_tokens=inputs.get("max_tokens", 1000),
                    stream=True
                )
                
                content = ""
                async for chunk in response:
                    if chunk.choices[0].delta.get("content"):
                        content += chunk.choices[0].delta["content"]
                        yield {"type": "log", "level": "info", "message": f"Generated: {chunk.choices[0].delta['content']}"}
                
                yield {"type": "output", "data": {"text": content}}
                
            elif model_id.startswith("dall-e"):
                # Image generation
                response = await openai.Image.acreate(
                    model=model_id,
                    prompt=inputs.get("prompt", ""),
                    n=inputs.get("n", 1),
                    size=inputs.get("size", "1024x1024")
                )
                
                yield {"type": "output", "data": {"images": [img["url"] for img in response["data"]]}}
            
            yield {"type": "log", "level": "info", "message": "OpenAI execution completed"}
            
        except Exception as e:
            yield {"type": "error", "message": f"OpenAI execution failed: {str(e)}"}


class HuggingFaceProvider(AIProvider):
    """Hugging Face API provider"""
    
    def __init__(self):
        self.api_token = settings.huggingface_api_token
        self.base_url = "https://api-inference.huggingface.co/models"
    
    async def execute(self, model_id: str, inputs: Dict[str, Any], **kwargs) -> AsyncGenerator[Dict[str, Any], None]:
        """Execute Hugging Face model"""
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json"
        }
        
        async with httpx.AsyncClient() as client:
            try:
                yield {"type": "log", "level": "info", "message": f"Starting Hugging Face {model_id} execution"}
                
                response = await client.post(
                    f"{self.base_url}/{model_id}",
                    headers=headers,
                    json=inputs,
                    timeout=60.0
                )
                
                if response.status_code != 200:
                    yield {"type": "error", "message": f"Hugging Face API error: {response.text}"}
                    return
                
                result = response.json()
                yield {"type": "output", "data": result}
                yield {"type": "log", "level": "info", "message": "Hugging Face execution completed"}
                
            except Exception as e:
                yield {"type": "error", "message": f"Hugging Face execution failed: {str(e)}"}


class CustomProvider(AIProvider):
    """Custom HTTP endpoint provider"""
    
    async def execute(self, model_id: str, inputs: Dict[str, Any], **kwargs) -> AsyncGenerator[Dict[str, Any], None]:
        """Execute custom endpoint"""
        endpoint_url = kwargs.get("endpoint_url")
        if not endpoint_url:
            yield {"type": "error", "message": "Custom provider requires endpoint_url"}
            return
        
        headers = kwargs.get("headers", {"Content-Type": "application/json"})
        
        async with httpx.AsyncClient() as client:
            try:
                yield {"type": "log", "level": "info", "message": f"Starting custom endpoint execution: {endpoint_url}"}
                
                response = await client.post(
                    endpoint_url,
                    headers=headers,
                    json=inputs,
                    timeout=60.0
                )
                
                if response.status_code != 200:
                    yield {"type": "error", "message": f"Custom endpoint error: {response.text}"}
                    return
                
                result = response.json()
                yield {"type": "output", "data": result}
                yield {"type": "log", "level": "info", "message": "Custom endpoint execution completed"}
                
            except Exception as e:
                yield {"type": "error", "message": f"Custom endpoint execution failed: {str(e)}"}


class ProviderService:
    """Service to manage AI providers"""
    
    def __init__(self):
        self.providers = {
            "replicate": ReplicateProvider(),
            "openai": OpenAIProvider(),
            "huggingface": HuggingFaceProvider(),
            "custom": CustomProvider()
        }
    
    def get_provider(self, provider_name: str) -> AIProvider:
        """Get provider by name"""
        if provider_name not in self.providers:
            raise ValueError(f"Unknown provider: {provider_name}")
        return self.providers[provider_name]
    
    async def execute_template(self, agent_config: Dict[str, Any], inputs: Dict[str, Any], runtime_settings: Dict[str, Any]) -> AsyncGenerator[Dict[str, Any], None]:
        """Execute template with given configuration"""
        provider_name = agent_config.get("model_provider")
        model_id = agent_config.get("model_id")
        prompt_template = agent_config.get("prompt_template", "")
        
        if not provider_name or not model_id:
            yield {"type": "error", "message": "Missing provider or model configuration"}
            return
        
        # Process prompt template with inputs
        try:
            processed_prompt = prompt_template.format(**inputs)
            execution_inputs = {**inputs, "prompt": processed_prompt}
        except KeyError as e:
            yield {"type": "error", "message": f"Missing input parameter: {e}"}
            return
        
        provider = self.get_provider(provider_name)
        
        # Apply runtime settings
        max_run_seconds = runtime_settings.get("max_run_seconds", 300)
        
        try:
            # Execute with timeout
            async with asyncio.timeout(max_run_seconds):
                async for result in provider.execute(model_id, execution_inputs, **agent_config):
                    yield result
        except asyncio.TimeoutError:
            yield {"type": "error", "message": f"Execution timed out after {max_run_seconds} seconds"}