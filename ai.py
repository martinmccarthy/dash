#!/usr/bin/env python3
"""
AI helpers - personality generation via local Ollama models.

Optional .env settings:
    OLLAMA_HOST=http://localhost:11434
    OLLAMA_MODEL=llama3.2
"""

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OLLAMA_HOST = 'http://localhost:11434'
DEFAULT_OLLAMA_MODEL = 'qwen2.5:1.5b'
DEFAULT_EMBED_MODEL = 'nomic-embed-text'
DEFAULT_PERSONALITY_MODEL = os.path.join(_DIR, 'models', 'personality_tfidf_ridge.joblib')


def _env_get(key: str) -> str:
    """Read a single key from the .env file next to this script."""
    env_path = os.path.join(_DIR, '.env')
    if os.path.exists(env_path):
        try:
            with open(env_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        k, _, v = line.partition('=')
                        if k.strip() == key:
                            return v.strip()
        except OSError:
            pass
    return os.environ.get(key, '')


def _label_from_text(text: str) -> str:
    words = re.findall(r'[A-Za-z][A-Za-z-]+', text)
    stop = {'a', 'an', 'the', 'who', 'and', 'with', 'that', 'this', 'very', 'highly'}
    picked = [w.capitalize() for w in words if w.lower() not in stop][:3]
    return ' '.join(picked) or 'Generated Personality'


def _ollama_embed(text: str, model: str, host: str) -> list[float]:
    req = urllib.request.Request(
        f'{host.rstrip("/")}/api/embed',
        data=json.dumps({'model': model, 'input': text}).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            if 'embeddings' in data:
                return data['embeddings'][0]
            return data['embedding']
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise RuntimeError(
                f'Ollama embedding model "{model}" was not found. Run: ollama pull {model}'
            )
        detail = exc.read().decode('utf-8', errors='replace')
        raise RuntimeError(f'Ollama embedding API error ({exc.code}): {detail[:300]}')
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f'Could not reach Ollama at {host}. Start it with: ollama serve'
        ) from exc


def _ollama_chat_json(system: str, user: str, model: str, host: str) -> dict:
    payload = {
        'model': model,
        'stream': False,
        'format': 'json',
        'options': {'temperature': 0.1},
        'messages': [
            {'role': 'system', 'content': system},
            {'role': 'user', 'content': user},
        ],
    }
    req = urllib.request.Request(
        f'{host.rstrip("/")}/api/chat',
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            response = json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode('utf-8', errors='replace')
        if exc.code == 404:
            raise RuntimeError(f'Ollama model "{model}" was not found. Run: ollama pull {model}')
        raise RuntimeError(f'Ollama API error ({exc.code}): {detail[:300]}')
    except urllib.error.URLError as exc:
        raise RuntimeError(f'Could not reach Ollama at {host}. Start it with: ollama serve') from exc

    raw = (response.get('message') or {}).get('content', '').strip()
    raw = re.sub(r'^```[a-z]*\s*', '', raw)
    raw = re.sub(r'\s*```$', '', raw).strip()
    match = re.search(r'\{.*\}', raw, flags=re.DOTALL)
    if match:
        raw = match.group(0)
    return json.loads(raw)


def _rubric_score_personality(description: str, model: str, host: str) -> dict:
    system = (
        'You are scoring a persona on the Big Five OCEAN model. '
        'Infer traits semantically from the whole description, not by keyword matching. '
        'Use only what the description implies; keep a trait near 50 when there is little evidence. '
        'Score 1-100. For N, higher means more neurotic: anxious, stress-reactive, emotionally volatile. '
        'Use decisive scores when evidence is clear: 80-95 for strongly high traits, 5-25 for strongly low traits. '
        'Do not be conservative when the description explicitly implies an extreme. '
        'Respond only with valid JSON.'
    )
    user = (
        f'Persona description: {description}\n\n'
        'Trait meanings:\n'
        '- O Openness: imagination, intellectual curiosity, abstraction, novelty, unconventional thinking.\n'
        '- C Conscientiousness: organization, diligence, precision, discipline, perfectionism, follow-through.\n'
        '- E Extraversion: social energy, assertiveness, outgoingness, talkativeness, preference for groups.\n'
        '- A Agreeableness: empathy, cooperation, warmth, patience, conflict avoidance vs blunt antagonism.\n'
        '- N Neuroticism: anxiety, stress sensitivity, emotional reactivity, worry, tendency to fold under pressure.\n\n'
        'Examples of decisive inference:\n'
        '- A person who folds under pressure or is highly stressed should have high N.\n'
        '- A very shy, shut-in, socially avoidant person should have low E.\n'
        '- A person obsessed with perfect work should have high C.\n'
        '- A clever scientist or research-driven abstract thinker should have high O.\n\n'
        'Return exactly:\n'
        '{\n'
        '  "name": "<concise 2-4 word label>",\n'
        '  "O": <integer 1-100>,\n'
        '  "C": <integer 1-100>,\n'
        '  "E": <integer 1-100>,\n'
        '  "A": <integer 1-100>,\n'
        '  "N": <integer 1-100>\n'
        '}'
    )
    data = _ollama_chat_json(system, user, model, host)
    try:
        return {
            'name': str(data.get('name') or _label_from_text(description)).strip(),
            'scores': {k: max(1, min(100, int(data[k]))) for k in ('O', 'C', 'E', 'A', 'N')},
        }
    except (KeyError, ValueError, TypeError) as exc:
        raise RuntimeError(f'Unexpected rubric response structure: {exc}')


def _critique_scores(description: str, result: dict, model: str, host: str) -> dict:
    system = (
        'You audit Big Five scores for consistency with a persona description. '
        'Correct any score that contradicts the description. '
        'Use semantic reasoning, not keyword matching. '
        'N is Neuroticism: high N means anxious, stressed, volatile, pressure-sensitive. '
        'Return only valid JSON.'
    )
    user = (
        f'Persona description: {description}\n\n'
        f'Draft result: {json.dumps(result)}\n\n'
        'Check each trait independently. If evidence is strong, use decisive scores. '
        'Keep genuinely unspecified traits near 50. Return exactly:\n'
        '{\n'
        '  "name": "<concise 2-4 word label>",\n'
        '  "O": <integer 1-100>,\n'
        '  "C": <integer 1-100>,\n'
        '  "E": <integer 1-100>,\n'
        '  "A": <integer 1-100>,\n'
        '  "N": <integer 1-100>\n'
        '}'
    )
    data = _ollama_chat_json(system, user, model, host)
    try:
        return {
            'name': str(data.get('name') or result.get('name') or _label_from_text(description)).strip(),
            'scores': {k: max(1, min(100, int(data[k]))) for k in ('O', 'C', 'E', 'A', 'N')},
        }
    except (KeyError, ValueError, TypeError) as exc:
        raise RuntimeError(f'Unexpected critique response structure: {exc}')


TRAIT_RUBRICS = {
    'O': (
        'Openness',
        'imagination, intellectual curiosity, abstraction, creativity, novelty, unconventional thinking',
        'conventional, concrete, routine-bound, uninterested in abstract or novel ideas',
        'curious, clever, research-driven, theoretical, imaginative, abstract, creative',
    ),
    'C': (
        'Conscientiousness',
        'organization, diligence, precision, discipline, perfectionism, follow-through, careful standards',
        'disorganized, careless, impulsive, unreliable, indifferent to standards or detail',
        'perfectionistic, exacting, deeply invested in getting work right, disciplined, meticulous',
    ),
    'E': (
        'Extraversion',
        'social energy, assertiveness, outgoingness, talkativeness, preference for group interaction',
        'shy, withdrawn, socially avoidant, quiet, isolated, shut-in, reserved',
        'outgoing, assertive, socially energized, talkative, group-oriented',
    ),
    'A': (
        'Agreeableness',
        'empathy, cooperation, warmth, patience, generosity, concern for harmony',
        'antagonistic, cold, hostile, combative, suspicious, callous, deliberately unkind',
        'kind, cooperative, warm, forgiving, conflict-avoidant, empathetic',
    ),
    'N': (
        'Neuroticism',
        'anxiety, stress sensitivity, emotional reactivity, worry, volatility, folding under pressure',
        'calm, emotionally stable, resilient, unflappable, steady under pressure',
        'highly stressed, anxious, overwhelmed, pressure-sensitive, emotionally reactive',
    ),
}


def _score_trait(description: str, trait: str, model: str, host: str) -> int:
    name, high_def, low_def, examples = TRAIT_RUBRICS[trait]
    system = (
        f'You score only one Big Five trait: {name}. '
        'Infer semantically from the full persona description. Do not use keyword matching. '
        'If there is little evidence about this trait, score near 50. '
        'Use decisive scores when the evidence is clear. Respond only with valid JSON.'
    )
    user = (
        f'Persona description: {description}\n\n'
        f'Trait: {name} ({trait})\n'
        f'High {name} means: {high_def}.\n'
        f'Low {name} means: {low_def}.\n'
        f'Common high-evidence patterns include: {examples}.\n\n'
        'Score from 1 to 100. Return exactly: {"score": <integer 1-100>}'
    )
    data = _ollama_chat_json(system, user, model, host)
    try:
        return max(1, min(100, int(data['score'])))
    except (KeyError, ValueError, TypeError) as exc:
        raise RuntimeError(f'Unexpected {trait} score response: {exc}')


def _normalize_to_question_answers(description: str, model: str, host: str) -> dict[str, str]:
    system = (
        'Convert a short personality description into five first-person questionnaire answers. '
        'Do not score the personality. Do not exaggerate. Keep each answer one sentence. '
        'If the description does not mention a trait, write a neutral, middle-of-the-road answer for that trait. '
        'Only make a trait low or high when the description clearly implies it. '
        'Trait relevance rules: shy, quiet, reserved, introverted, outgoing, social, assertive, or talkative describe Extraversion. '
        'Curious, creative, imaginative, practical, conventional, or novelty-seeking describe Openness. '
        'Organized, disciplined, careless, spontaneous, meticulous, or reliable describe Conscientiousness. '
        'Kind, cooperative, blunt, skeptical, empathetic, or confrontational describe Agreeableness. '
        'Anxious, worried, calm, reactive, moody, or resilient describe Neuroticism. '
        'Do not mark unrelated traits as mentioned. '
        'Return only valid JSON.'
    )
    user = (
        f'Persona description: {description}\n\n'
        'Return exactly these flat keys. Mentioned fields must be true only when the persona description clearly implies that trait:\n'
        '{\n'
        '  "O_mentioned": false,\n'
        '  "O_answer": "neutral first-person answer about curiosity, creativity, novelty, and perspective-taking",\n'
        '  "C_mentioned": false,\n'
        '  "C_answer": "neutral first-person answer about organization, planning, discipline, and follow-through",\n'
        '  "E_mentioned": false,\n'
        '  "E_answer": "first-person answer about social energy, assertiveness, attention, and group participation",\n'
        '  "A_mentioned": false,\n'
        '  "A_answer": "neutral first-person answer about cooperation, empathy, conflict, and compromise",\n'
        '  "N_mentioned": false,\n'
        '  "N_answer": "neutral first-person answer about anxiety, stress, worry, mood, and emotional reactivity"\n'
        '}'
    )
    data = _ollama_chat_json(system, user, model, host)
    answers = {}
    for trait in ('O', 'C', 'E', 'A', 'N'):
        if f'{trait}_answer' in data or f'{trait}_mentioned' in data:
            answers[trait] = {
                'mentioned': bool(data.get(f'{trait}_mentioned')),
                'answer': str(data.get(f'{trait}_answer') or description).strip() or description,
            }
            continue

        value = data.get(trait, {})
        if isinstance(value, dict):
            answers[trait] = {
                'mentioned': bool(value.get('mentioned')),
                'answer': str(value.get('answer') or description).strip() or description,
            }
        else:
            answers[trait] = {'mentioned': True, 'answer': str(value or description).strip() or description}
    return answers


def _generate_personality_with_tiny_model(description: str) -> dict | None:
    model_path = _env_get('PERSONALITY_MODEL_PATH') or DEFAULT_PERSONALITY_MODEL
    if not Path(model_path).exists():
        return None
    if len(re.findall(r'[A-Za-z][A-Za-z-]+', description)) <= 3:
        return None

    try:
        import joblib
    except ImportError:
        raise RuntimeError(
            'A local personality model exists, but joblib/scikit-learn is not installed.\n'
            'Run: pip install -r requirements.txt'
        )

    try:
        bundle = joblib.load(model_path)
        traits = bundle.get('traits', ('O', 'C', 'E', 'A', 'N'))
        mode = bundle.get('mode')
        host = (_env_get('OLLAMA_HOST') or DEFAULT_OLLAMA_HOST).rstrip('/')
        chat_model = _env_get('OLLAMA_MODEL') or DEFAULT_OLLAMA_MODEL
        normalized = None
        if mode in ('question_traits', 'question_traits_embed'):
            normalized = _normalize_to_question_answers(description, chat_model, host)

        if mode and mode.endswith('_embed'):
            embed_model = bundle.get('embed_model') or _env_get('OLLAMA_EMBED_MODEL') or DEFAULT_EMBED_MODEL
            x = [_ollama_embed(description, embed_model, host)]
        else:
            x = [description]

        if mode in ('question_traits', 'question_traits_embed'):
            scores = {}
            for trait in traits:
                trait_info = normalized.get(trait, {'mentioned': True, 'answer': description})
                if not trait_info.get('mentioned'):
                    scores[trait] = 50
                    continue
                trait_text = trait_info.get('answer') or description
                if mode.endswith('_embed'):
                    trait_x = [_ollama_embed(trait_text, embed_model, host)]
                else:
                    trait_x = [trait_text]
                value = bundle['models'][trait].predict(trait_x)[0]
                scores[trait] = max(1, min(100, int(round(value))))
        else:
            pred = bundle['model'].predict(x)[0]
            scores = {trait: max(1, min(100, int(round(value)))) for trait, value in zip(traits, pred)}
    except Exception as exc:
        raise RuntimeError(f'Local personality model failed: {exc}')

    if all(value == 50 for value in scores.values()):
        return None
    return {'name': _label_from_text(description), 'scores': scores}


def generate_personality(description: str) -> dict:
    """
    Score a personality description on the OCEAN Big Five model.

    If models/personality_tfidf_ridge.joblib exists, use the tiny local trained
    model. Otherwise fall back to a local Ollama chat model.

    Returns:
        {'name': str, 'scores': {'O': int, 'C': int, 'E': int, 'A': int, 'N': int}}

    Raises:
        RuntimeError - Ollama call failed or response could not be parsed
    """
    model = _env_get('OLLAMA_MODEL') or DEFAULT_OLLAMA_MODEL
    host = (_env_get('OLLAMA_HOST') or DEFAULT_OLLAMA_HOST).rstrip('/')
    label_result = _rubric_score_personality(description, model, host)
    scores = {trait: _score_trait(description, trait, model, host) for trait in ('O', 'C', 'E', 'A', 'N')}
    return {'name': label_result['name'], 'scores': scores}
