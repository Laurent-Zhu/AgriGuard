import json
import os
import re
import urllib.error
import urllib.request

from .faiss_retriever import RAGServiceUnavailable


class LLMServiceUnavailable(Exception):
    """云端大模型 API 不可用。"""


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}


REQUIRED_FIELDS = [
    'pest_type',
    'recommended_drug',
    'dosage',
    'frequency',
    'safety_tips',
    'source',
]


class LLMClient:
    def __init__(self):
        self._use_mock = _env_bool('USE_MOCK_RAG', False)
        self._api_key = os.getenv('LLM_API_KEY', '').strip()
        self._api_base = os.getenv('LLM_API_BASE', 'https://api.openai.com/v1').rstrip('/')
        self._model = os.getenv('LLM_MODEL', 'gpt-4o-mini')

    @property
    def is_available(self) -> bool:
        if self._use_mock:
            return False
        return bool(self._api_key)

    def generate_treatment(self, pest_type: str, contexts: list[dict]) -> dict:
        if not self.is_available:
            raise LLMServiceUnavailable('LLM API key is not configured')

        context_text = '\n\n'.join(
            f"[来源: {c.get('source', '未知')}]\n{c.get('text', '')}" for c in contexts
        )
        prompt = (
            f'你是农业病虫害防治专家。根据以下知识库片段，为虫害「{pest_type}」生成结构化防治方案。\n'
            '必须严格输出 JSON 对象，字段为：pest_type, recommended_drug, dosage, frequency, '
            'safety_tips, source。所有字段不得为空，source 必须来自知识片段中的资料来源，不得编造。\n'
            f'知识库片段：\n{context_text}'
        )

        payload = {
            'model': self._model,
            'messages': [
                {'role': 'system', 'content': '只返回 JSON 对象，不要 markdown 代码块。'},
                {'role': 'user', 'content': prompt},
            ],
            'temperature': 0.2,
        }

        request = urllib.request.Request(
            f'{self._api_base}/chat/completions',
            data=json.dumps(payload).encode('utf-8'),
            headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {self._api_key}',
            },
            method='POST',
        )

        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = json.loads(response.read().decode('utf-8'))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise LLMServiceUnavailable(str(exc)) from exc

        content = body['choices'][0]['message']['content']
        return _parse_json_response(content, pest_type)


def _parse_json_response(content: str, pest_type: str) -> dict:
    text = content.strip()
    fence_match = re.search(r'```(?:json)?\s*(.*?)\s*```', text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1)

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMServiceUnavailable(f'Invalid LLM JSON: {exc}') from exc

    data['pest_type'] = data.get('pest_type') or pest_type
    return data


_llm_client = None


def get_llm_client() -> LLMClient:
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client


def reset_llm_client():
    global _llm_client
    _llm_client = None
