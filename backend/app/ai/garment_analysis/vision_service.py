import base64
import json
import logging
from pathlib import Path
from typing import Optional, Union
import httpx
from pydantic import ValidationError

from app.ai.gateway.ollama_gateway import ollama_http_timeout
from app.schemas.garment_vision_schema import GarmentVisionAnalysis

logger = logging.getLogger(__name__)


class GarmentVisionService:
    def __init__(
        self,
        ollama_base_url: str = "http://127.0.0.1:11434",
        model_name: str = "llama3.2-vision:latest",
        timeout_seconds: float = 45.0,
    ):
        self.ollama_base_url = ollama_base_url.rstrip("/")
        self.model_name = model_name
        self.timeout = timeout_seconds

    @staticmethod
    def _encode_image_to_base64(image_input: Union[str, Path, bytes]) -> str:
        """Encodes an image file path or raw bytes to a base64 string."""
        if isinstance(image_input, (str, Path)):
            with open(image_input, "rb") as image_file:
                return base64.b64encode(image_file.read()).decode("utf-8")
        elif isinstance(image_input, bytes):
            return base64.b64encode(image_input).decode("utf-8")
        raise ValueError("Unsupported image input type. Provide a file path or bytes.")

    def _build_system_prompt(self) -> str:
        return (
            "You are a professional fashion AI stylist and computer vision analyst for the Assorti system.\n"
            "Analyze the garment in the image and extract structured fashion metadata.\n"
            "You MUST respond ONLY with a valid JSON object matching this exact schema (no markdown, no backticks, no commentary):\n"
            "{\n"
            '  "category": "top | bottom | dress | outerwear | shoes | bag | accessory",\n'
            '  "subcategory": "specific item type",\n'
            '  "primary_color": "dominant color",\n'
            '  "secondary_colors": ["accent colors"],\n'
            '  "color_temperature": "warm | cool | neutral",\n'
            '  "fabric": "estimated fabric type",\n'
            '  "texture": "matte | glossy | textured | sheer | smooth",\n'
            '  "silhouette": "fitted | slim | regular | loose | oversized | structured",\n'
            '  "formality_score": 1 to 10,\n'
            '  "seasons": ["summer", "winter", "spring", "fall", "all_season"],\n'
            '  "style_tags": ["classic", "minimalist", "streetwear", "old_money", ...],\n'
            '  "is_statement_piece": true or false,\n'
            '  "layer_role": "base | mid | outer | accessory"\n'
            "}"
        )

    async def analyze_garment_image(
        self, image_input: Union[str, Path, bytes]
    ) -> Optional[GarmentVisionAnalysis]:
        """
        Sends the image to local Ollama Vision and parses the structured response.
        """
        try:
            base64_image = self._encode_image_to_base64(image_input)
            payload = {
                "model": self.model_name,
                "messages": [
                    {
                        "role": "user",
                        "content": self._build_system_prompt(),
                        "images": [base64_image],
                    }
                ],
                "format": "json",
                "stream": False,
                "options": {
                    "temperature": 0.1,  # Low temperature for deterministic classification
                },
            }

            async with httpx.AsyncClient(timeout=ollama_http_timeout(self.timeout)) as client:
                response = await client.post(
                    f"{self.ollama_base_url}/api/chat",
                    json=payload,
                )
                response.raise_for_status()

            response_data = response.json()
            raw_content = response_data.get("message", {}).get("content", "{}")

            # Parse JSON and validate against Pydantic schema
            parsed_json = json.loads(raw_content)
            validated_metadata = GarmentVisionAnalysis(**parsed_json)
            return validated_metadata

        except httpx.HTTPError as http_err:
            logger.error(f"Ollama Vision HTTP error: {http_err}")
            return None
        except (json.JSONDecodeError, ValidationError) as parse_err:
            logger.error(f"Failed to parse or validate Ollama Vision JSON output: {parse_err}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error in GarmentVisionService: {e}")
            return None