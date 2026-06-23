import base64
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

_CONFIDENCE_THRESHOLD = 0.25  # VLM self-reported confidence below this is discarded

_SYSTEM = '你是农业虫害识别专家，擅长识别各类农业害虫。所有面向农户展示的名称必须使用中文。'

_PROMPT = (
    '请仔细观察图片中的昆虫或节肢动物并识别种类。\n'
    '输出 JSON 对象，字段：pest_type（英文俗名或学名，用于诊断）、zh_name（中文常用虫害名，用于界面展示，必须为中文）、'
    'confidence（0-1置信度）、is_pest（是否为农业害虫，布尔值）。\n'
    '如果识别到英文名或拉丁学名，必须同时给出对应中文常用名；例如 Cnaphalocrocis medinalis 的 zh_name 必须是 稻纵卷叶螟。\n'
    '若图中无昆虫，输出 {"pest_type": null, "zh_name": null, "confidence": 0, "is_pest": false}。\n'
    '只返回 JSON，不要 markdown 代码块。'
)


class VLMUnavailable(Exception):
    pass


class VLMClient:
    def __init__(self):
        self._api_key = os.getenv('VLM_API_KEY', '').strip()
        self._api_base = os.getenv('VLM_API_BASE', 'https://api.openai.com/v1').rstrip('/')
        self._model = os.getenv('VLM_MODEL', 'gpt-4o')

    @property
    def is_available(self) -> bool:
        return bool(self._api_key)

    def identify(self, image_path: str) -> dict | None:
        """
        Submit image to a vision-capable LLM (OpenAI-compatible API).

        Returns a dict with normalized fields plus raw_response. Low-confidence
        or non-pest answers are returned with accepted=False so callers can
        keep them for diagnostics while falling back to YOLO.

        Raises VLMUnavailable on configuration or network errors so the caller
        can fall through to returning the best available result.
        """
        if not self.is_available:
            raise VLMUnavailable('VLM_API_KEY not set')

        path = Path(image_path)
        suffix = path.suffix.lower()
        mime = {
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.webp': 'image/webp',
        }.get(suffix, 'image/jpeg')

        with path.open('rb') as f:
            b64 = base64.b64encode(f.read()).decode()

        payload = {
            'model': self._model,
            'messages': [
                {'role': 'system', 'content': _SYSTEM},
                {
                    'role': 'user',
                    'content': [
                        {
                            'type': 'image_url',
                            'image_url': {'url': f'data:{mime};base64,{b64}'},
                        },
                        {'type': 'text', 'text': _PROMPT},
                    ],
                },
            ],
            'thinking': {'type': 'disabled'},
        }

        req = urllib.request.Request(
            f'{self._api_base}/chat/completions',
            data=json.dumps(payload).encode(),
            headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {self._api_key}',
            },
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                body = json.loads(resp.read().decode())
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise VLMUnavailable(str(exc)) from exc

        text = body['choices'][0]['message']['content'].strip()
        fence = re.search(r'```(?:json)?\s*(.*?)\s*```', text, re.DOTALL)
        if fence:
            text = fence.group(1)

        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise VLMUnavailable(f'Invalid JSON from VLM: {exc}') from exc

        pest_type = (data.get('pest_type') or '').strip() or None
        confidence = float(data.get('confidence', 0))

        return {
            'pest_type': pest_type,
            'zh_name': (data.get('zh_name') or '').strip() or None,
            'confidence': round(confidence, 4),
            'is_pest': bool(data.get('is_pest', True)),
            'accepted': bool(pest_type) and confidence >= _CONFIDENCE_THRESHOLD,
            'raw_response': data,
            'source': 'vlm',
            'model_version': self._model,
            'model': self._model,
        }


_client: VLMClient | None = None


def get_vlm_client() -> VLMClient:
    global _client
    if _client is None:
        _client = VLMClient()
    return _client


def reset_vlm_client() -> None:
    global _client
    _client = None
