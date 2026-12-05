#!/usr/bin/env python3
"""List free models from OpenRouter API."""

import asyncio
import httpx


async def main():
    url = "https://openrouter.ai/api/v1/models"
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(url)
        response.raise_for_status()
        data = response.json()
    
    free_models = []
    for model in data.get("data", []):
        model_id = model.get("id", "")
        if model_id.endswith(":free"):
            name = model.get("name", "")
            context_length = model.get("context_length", 0)
            free_models.append({
                "id": model_id,
                "name": name,
                "context_length": context_length
            })
    
    # Sort by name
    free_models.sort(key=lambda m: m["name"].lower())
    
    print(f"Found {len(free_models)} free models:\n")
    for m in free_models:
        print(f"  - {m['id']}")
        print(f"    Name: {m['name']}")
        print(f"    Context: {m['context_length']:,}")
        print()


if __name__ == "__main__":
    asyncio.run(main())