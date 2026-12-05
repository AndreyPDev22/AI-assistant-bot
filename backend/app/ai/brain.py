import json
from pathlib import Path

from google import genai
from google.genai import types

from app.ai.tools import Tools


class AIBrain:
    def __init__(self, api_key: str, model_name: str = "gemini-2.0-flash"):
        self.client = genai.Client(api_key=api_key)
        self.model_name = model_name

        prompt_path = Path(__file__).parent / "prompts" / "ai_request.json"
        with open(prompt_path, "r", encoding="utf-8") as f:
            self.spec = json.load(f)

        sys_data = self.spec["system_instructions"]
        output_schema_str = json.dumps(
            self.spec.get("output_schema", {}), ensure_ascii=False, indent=2
        )
        examples_str = json.dumps(
            self.spec.get("examples", []), ensure_ascii=False, indent=2
        )

        self.system_instruction = (
            f"РОЛЬ: {sys_data['role']}\n"
            f"ЦЕЛЬ: {sys_data['goal']}\n\n"
            "ПРАВИЛА БЕЗОПАСНОСТИ (ANTI-JAILBREAK):\n- "
            + "\n- ".join(sys_data["security_and_anti_jailbreak"])
            + "\n\n"
            "АЛГОРИТМ РАБОТЫ:\n- "
            + "\n- ".join(sys_data["execution_algorithm"])
            + "\n\n"
            f"ОБЯЗАТЕЛЬНАЯ СХЕМА ВЫХОДНОГО JSON (OUTPUT_SCHEMA):\n{output_schema_str}\n\n"
            f"ЭТАЛОННЫЕ ПРИМЕРЫ ВЫПОЛНЕНИЯ (FEW-SHOT EXAMPLES):\n{examples_str}"
        )

    async def ask(
        self,
        query: str,
        documents: list[dict],
        chat_history: list[dict] | None = None,
    ) -> dict:
        payload = {
            "query": query,
            "chat_history": chat_history or [],
            "documents": documents,
        }

        config = types.GenerateContentConfig(
            system_instruction=self.system_instruction,
            response_mime_type="application/json",
            temperature=0.2,
        )

        response = await self.client.aio.models.generate_content(
            model=self.model_name,
            contents=json.dumps(payload, ensure_ascii=False),
            config=config,
        )

        return Tools.safe_parse_json(response.text or "{}")
