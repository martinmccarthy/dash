#!/usr/bin/env python3
"""
Train or run a tiny local OCEAN personality scorer.

This is intentionally small: TF-IDF features plus a multi-output Ridge regressor.
It trains on CSV or JSONL rows with a free-text description and O/C/E/A/N scores.

Examples:
    python train_personality_model.py seed --out data/personality_seed.csv
    python train_personality_model.py train data/personality_seed.csv --text-col text
    python train_personality_model.py predict "calm, meticulous analyst who likes evidence"
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from statistics import mean

TRAITS = ('O', 'C', 'E', 'A', 'N')
DEFAULT_MODEL_PATH = Path('models/personality_tfidf_ridge.joblib')
DEFAULT_OLLAMA_HOST = 'http://localhost:11434'
DEFAULT_EMBED_MODEL = 'nomic-embed-text'
QUESTION_TEXT_COLS = {
    'O': 'q1_response',
    'C': 'q2_response',
    'E': 'q3_response',
    'A': 'q4_response',
    'N': 'q5_response',
}

COL_ALIASES = {
    'O': ('O', 'openness', 'Openness', 'Openness_Score'),
    'C': ('C', 'conscientiousness', 'Conscientiousness', 'Conscientiousness_Score'),
    'E': ('E', 'extraversion', 'Extraversion', 'Extraversion_Score'),
    'A': ('A', 'agreeableness', 'Agreeableness', 'Agreeableness_Score'),
    'N': ('N', 'neuroticism', 'Neuroticism', 'Neuroticism_Score', 'emotional_stability', 'Emotional_Stability'),
}

SEED_ROWS = [
    ('Warm Support Lead', 'patient empathetic customer support lead who stays calm with upset users and resolves issues carefully', 58, 82, 66, 88, 84),
    ('Evidence Analyst', 'precise research analyst who loves nuance evidence citations tradeoffs and politely challenges weak assumptions', 82, 86, 38, 64, 76),
    ('Creative Director', 'bold expressive creative director who generates unusual ideas moves fast and gives confident taste based feedback', 94, 54, 82, 58, 67),
    ('Operations Coach', 'structured dependable operations coach who breaks chaos into checklists notices risk and keeps people accountable', 54, 92, 55, 68, 81),
    ('Quiet Engineer', 'reserved systems engineer who prefers solitary deep work direct language tested methods and low social overhead', 48, 84, 18, 45, 78),
    ('Community Host', 'energetic welcoming community host who starts conversations keeps morale high and smooths over disagreement', 67, 62, 91, 86, 73),
    ('Crisis Commander', 'decisive calm crisis commander who ignores noise prioritizes action and remains composed under heavy pressure', 52, 88, 70, 42, 95),
    ('Gentle Mentor', 'kind reflective mentor who listens closely encourages growth avoids harsh judgment and adapts to feelings', 76, 67, 48, 93, 80),
    ('Contrarian Critic', 'skeptical blunt critic who values accuracy over harmony challenges ideas and dislikes vague emotional framing', 61, 72, 43, 18, 71),
    ('Inventive Explorer', 'curious adventurous explorer who enjoys abstract theories experiments novelty metaphors and open ended discovery', 98, 42, 61, 57, 62),
    ('Methodical Auditor', 'meticulous auditor who is formal detail obsessed risk aware cautious organized and uncomfortable with ambiguity', 35, 96, 28, 51, 74),
    ('Casual Improviser', 'spontaneous relaxed improviser who resists strict plans follows energy and solves things informally', 73, 22, 64, 66, 59),
]


def _load_env_value(name: str) -> str:
    env_path = Path('.env')
    if env_path.exists():
        for line in env_path.read_text(encoding='utf-8').splitlines():
            if line.strip() and not line.lstrip().startswith('#') and '=' in line:
                key, _, value = line.partition('=')
                if key.strip() == name:
                    return value.strip()
    return os.environ.get(name, '')


def _ollama_embed(text: str, model: str, host: str) -> list[float]:
    return _ollama_embed_batch([text], model, host)[0]


def _ollama_embed_batch(texts: list[str], model: str, host: str) -> list[list[float]]:
    req = urllib.request.Request(
        f'{host.rstrip("/")}/api/embed',
        data=json.dumps({'model': model, 'input': texts}).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode('utf-8', errors='replace')
        if exc.code == 404:
            raise SystemExit(f'Ollama embedding model "{model}" was not found. Run: ollama pull {model}')
        raise SystemExit(f'Ollama API error ({exc.code}): {detail[:300]}')
    except urllib.error.URLError as exc:
        raise SystemExit(f'Could not reach Ollama at {host}. Start it with: ollama serve') from exc
    if 'embeddings' in data:
        return data['embeddings']
    if 'embedding' in data:
        return [data['embedding']]
    raise SystemExit(f'Ollama embedding response did not contain embeddings: {str(data)[:300]}')


def _ollama_embed_many(texts: list[str], model: str, host: str) -> list[list[float]]:
    vectors = []
    total = len(texts)
    batch_size = 64
    for start in range(0, total, batch_size):
        end = min(start + batch_size, total)
        print(f'  embedding {end}/{total} with {model}')
        vectors.extend(_ollama_embed_batch(texts[start:end], model, host))
    return vectors


def _read_rows(path: Path) -> list[dict]:
    if path.suffix.lower() == '.jsonl':
        for encoding in ('utf-8-sig', 'cp1252'):
            try:
                with path.open('r', encoding=encoding) as f:
                    return [json.loads(line) for line in f if line.strip()]
            except UnicodeDecodeError:
                continue
    for encoding in ('utf-8-sig', 'cp1252'):
        try:
            with path.open('r', encoding=encoding, newline='') as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError:
            continue
    raise SystemExit(f'Could not read {path} as UTF-8 or Windows-1252 text.')


def _find_col(row: dict, aliases: tuple[str, ...]) -> str | None:
    lower = {str(k).lower(): k for k in row}
    for alias in aliases:
        if alias in row:
            return alias
        if alias.lower() in lower:
            return lower[alias.lower()]
    return None


def _score_to_100(value, scale: str) -> float:
    v = float(value)
    if scale == 'auto':
        if 0 <= v <= 1:
            return v * 100
        if 1 <= v <= 5:
            return (v - 1) / 4 * 99 + 1
    elif scale == 'zero_one':
        return v * 100
    elif scale == 'one_five':
        return (v - 1) / 4 * 99 + 1
    return v


def _text_from_row(row: dict, text_col: str) -> str:
    if text_col != 'auto':
        return str(row.get(text_col, '')).strip()

    for candidate in ('text', 'description', 'persona', 'profile'):
        if candidate in row and str(row.get(candidate, '')).strip():
            return str(row[candidate]).strip()

    response_cols = sorted(
        [col for col in row if re.fullmatch(r'q\d+_response', str(col), flags=re.IGNORECASE)],
        key=lambda col: int(re.search(r'\d+', str(col)).group(0)),
    )
    if response_cols:
        return ' '.join(str(row[col]).strip() for col in response_cols if str(row[col]).strip())

    return ''


def _prepare_data(rows: list[dict], text_col: str, scale: str):
    texts: list[str] = []
    targets: list[list[float]] = []

    if not rows:
        raise SystemExit('No rows found in dataset.')

    trait_cols = {trait: _find_col(rows[0], COL_ALIASES[trait]) for trait in TRAITS}
    missing = [trait for trait, col in trait_cols.items() if col is None]
    if missing:
        raise SystemExit(f'Missing trait column(s): {", ".join(missing)}')
    if text_col != 'auto' and text_col not in rows[0]:
        raise SystemExit(f'Text column "{text_col}" was not found.')

    for row in rows:
        text = _text_from_row(row, text_col)
        if not text:
            continue
        scores = []
        for trait in TRAITS:
            value = _score_to_100(row[trait_cols[trait]], scale)
            scores.append(max(1, min(100, value)))
        texts.append(text)
        targets.append(scores)

    if len(texts) < 5:
        raise SystemExit('Need at least 5 usable rows to train.')
    return texts, targets


def _has_question_text(rows: list[dict]) -> bool:
    if not rows:
        return False
    lower = {str(k).lower() for k in rows[0]}
    return all(col.lower() in lower for col in QUESTION_TEXT_COLS.values())


def _prepare_question_trait_data(rows: list[dict], scale: str):
    if not rows:
        raise SystemExit('No rows found in dataset.')

    trait_cols = {trait: _find_col(rows[0], COL_ALIASES[trait]) for trait in TRAITS}
    missing = [trait for trait, col in trait_cols.items() if col is None]
    if missing:
        raise SystemExit(f'Missing trait column(s): {", ".join(missing)}')

    lower_cols = {str(k).lower(): k for k in rows[0]}
    text_cols = {
        trait: lower_cols[QUESTION_TEXT_COLS[trait].lower()]
        for trait in TRAITS
    }
    data = {trait: {'texts': [], 'targets': []} for trait in TRAITS}

    for row in rows:
        for trait in TRAITS:
            text = str(row.get(text_cols[trait], '')).strip()
            if not text:
                continue
            value = _score_to_100(row[trait_cols[trait]], scale)
            data[trait]['texts'].append(text)
            data[trait]['targets'].append(max(1, min(100, value)))

    for trait in TRAITS:
        if len(data[trait]['texts']) < 5:
            raise SystemExit(f'Need at least 5 usable rows for trait {trait}.')
    return data


def _label_from_text(text: str) -> str:
    words = re.findall(r'[A-Za-z][A-Za-z-]+', text)
    stop = {'a', 'an', 'the', 'who', 'and', 'with', 'that', 'this', 'very', 'highly'}
    picked = [w.capitalize() for w in words if w.lower() not in stop][:3]
    return ' '.join(picked) or 'Generated Personality'


def cmd_seed(args):
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(('name', 'text', *TRAITS))
        writer.writerows(SEED_ROWS)
    print(f'Wrote starter dataset: {path}')
    print('This is only a smoke-test seed, not a real psychometric dataset.')


def cmd_train(args):
    try:
        import joblib
        import numpy as np
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.neighbors import KNeighborsRegressor
        from sklearn.linear_model import Ridge
        from sklearn.metrics import mean_absolute_error
        from sklearn.model_selection import train_test_split
        from sklearn.pipeline import Pipeline
    except ImportError as exc:
        raise SystemExit(
            f'Missing training dependency: {exc.name}\n'
            'Run: pip install -r requirements.txt'
        )

    rows = _read_rows(Path(args.dataset))
    embed_host = (_load_env_value('OLLAMA_HOST') or DEFAULT_OLLAMA_HOST).rstrip('/')
    vectorizer = lambda: TfidfVectorizer(
        analyzer='char_wb',
        ngram_range=(3, 5),
        min_df=args.min_df,
        max_features=args.max_features,
    )

    if args.question_cols and _has_question_text(rows):
        trait_data = _prepare_question_trait_data(rows, args.scale)
        models = {}
        maes = []
        print('Training question-aligned trait models:')
        for trait in TRAITS:
            texts = trait_data[trait]['texts']
            targets = trait_data[trait]['targets']
            if args.backend == 'ollama-embed':
                x_all = np.array(_ollama_embed_many(texts, args.embed_model, embed_host))
                model = KNeighborsRegressor(
                    n_neighbors=min(args.neighbors, len(texts)),
                    weights='distance',
                    metric='cosine',
                )
            else:
                x_all = texts
                model = Pipeline([
                    ('tfidf', vectorizer()),
                    ('ridge', Ridge(alpha=args.alpha)),
                ])
            if len(texts) >= 20 and args.test_size > 0:
                x_train, x_test, y_train, y_test = train_test_split(
                    x_all, targets, test_size=args.test_size, random_state=42,
                )
                model.fit(x_train, y_train)
                preds = model.predict(x_test)
                mae = mean_absolute_error(y_test, preds)
                maes.append(mae)
                print(f'  {trait}: {mae:.2f} MAE from {QUESTION_TEXT_COLS[trait]}')
                model.fit(x_all, targets)
            else:
                model.fit(x_all, targets)
                print(f'  {trait}: trained from {len(texts)} rows')
            models[trait] = model
        if maes:
            print(f'  avg: {mean(maes):.2f}')
        bundle = {
            'mode': 'question_traits_embed' if args.backend == 'ollama-embed' else 'question_traits',
            'models': models,
            'traits': TRAITS,
            'question_text_cols': QUESTION_TEXT_COLS,
            'embed_model': args.embed_model if args.backend == 'ollama-embed' else '',
        }
        row_count = min(len(trait_data[trait]['texts']) for trait in TRAITS)
    else:
        texts, targets = _prepare_data(rows, args.text_col, args.scale)
        if args.backend == 'ollama-embed':
            x_all = np.array(_ollama_embed_many(texts, args.embed_model, embed_host))
            model = KNeighborsRegressor(
                n_neighbors=min(args.neighbors, len(texts)),
                weights='distance',
                metric='cosine',
            )
        else:
            x_all = texts
            model = Pipeline([
                ('tfidf', vectorizer()),
                ('ridge', Ridge(alpha=args.alpha)),
            ])

        if len(texts) >= 20 and args.test_size > 0:
            x_train, x_test, y_train, y_test = train_test_split(
                x_all, targets, test_size=args.test_size, random_state=42,
            )
            model.fit(x_train, y_train)
            preds = model.predict(x_test)
            maes = [
                mean_absolute_error([row[i] for row in y_test], [row[i] for row in preds])
                for i, _trait in enumerate(TRAITS)
            ]
            print('Holdout MAE by trait:')
            for trait, mae in zip(TRAITS, maes):
                print(f'  {trait}: {mae:.2f}')
            print(f'  avg: {mean(maes):.2f}')
            model.fit(x_all, targets)
        else:
            model.fit(x_all, targets)
            print('Dataset is small; skipped holdout evaluation.')
        bundle = {
            'mode': 'combined_text_embed' if args.backend == 'ollama-embed' else 'combined_text',
            'model': model,
            'traits': TRAITS,
            'embed_model': args.embed_model if args.backend == 'ollama-embed' else '',
        }
        row_count = len(texts)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, out)
    print(f'Trained on {row_count} rows.')
    print(f'Saved model: {out}')


def cmd_predict(args):
    try:
        import joblib
    except ImportError as exc:
        raise SystemExit(
            f'Missing prediction dependency: {exc.name}\n'
            'Run: pip install -r requirements.txt'
        )

    path = Path(args.model or _load_env_value('PERSONALITY_MODEL_PATH') or DEFAULT_MODEL_PATH)
    bundle = joblib.load(path)
    mode = bundle.get('mode')
    if mode and mode.endswith('_embed'):
        host = (_load_env_value('OLLAMA_HOST') or DEFAULT_OLLAMA_HOST).rstrip('/')
        embed_model = bundle.get('embed_model') or args.embed_model
        x = [_ollama_embed(args.text, embed_model, host)]
    else:
        host = (_load_env_value('OLLAMA_HOST') or DEFAULT_OLLAMA_HOST).rstrip('/')
        embed_model = bundle.get('embed_model') or args.embed_model
        x = [args.text]

    if mode in ('question_traits', 'question_traits_embed'):
        if args.normalize:
            from ai import DEFAULT_OLLAMA_MODEL, _normalize_to_question_answers
            chat_model = _load_env_value('OLLAMA_MODEL') or DEFAULT_OLLAMA_MODEL
            normalized = _normalize_to_question_answers(args.text, chat_model, host)
        else:
            normalized = {trait: args.text for trait in bundle['traits']}
        scores = {}
        for trait in bundle['traits']:
            trait_info = normalized.get(trait, {'mentioned': True, 'answer': args.text})
            if isinstance(trait_info, dict) and not trait_info.get('mentioned'):
                scores[trait] = 50
                continue
            trait_text = trait_info.get('answer', args.text) if isinstance(trait_info, dict) else trait_info
            trait_x = [_ollama_embed(trait_text, embed_model, host)] if mode.endswith('_embed') else [trait_text]
            value = bundle['models'][trait].predict(trait_x)[0]
            scores[trait] = max(1, min(100, int(round(value))))
    else:
        pred = bundle['model'].predict(x)[0]
        scores = {trait: max(1, min(100, int(round(value)))) for trait, value in zip(bundle['traits'], pred)}
    print(json.dumps({'name': args.name or _label_from_text(args.text), 'scores': scores}, indent=2))


def build_parser():
    parser = argparse.ArgumentParser(description='Train or run a tiny local OCEAN personality scorer.')
    sub = parser.add_subparsers(required=True)

    seed = sub.add_parser('seed', help='write a tiny starter CSV for smoke testing')
    seed.add_argument('--out', default='data/personality_seed.csv')
    seed.set_defaults(func=cmd_seed)

    train = sub.add_parser('train', help='train from a CSV or JSONL dataset')
    train.add_argument('dataset')
    train.add_argument('--text-col', default='auto')
    train.add_argument('--out', default=str(DEFAULT_MODEL_PATH))
    train.add_argument('--scale', choices=('auto', 'zero_one', 'one_five', 'one_hundred'), default='auto')
    train.add_argument('--max-features', type=int, default=20000)
    train.add_argument('--min-df', type=int, default=1)
    train.add_argument('--alpha', type=float, default=1.0)
    train.add_argument('--test-size', type=float, default=0.2)
    train.add_argument('--backend', choices=('tfidf', 'ollama-embed'), default='tfidf')
    train.add_argument('--embed-model', default=DEFAULT_EMBED_MODEL)
    train.add_argument('--neighbors', type=int, default=12)
    train.add_argument(
        '--question-cols',
        action=argparse.BooleanOptionalAction,
        default=True,
        help='train q1_response->O, q2_response->C, q3_response->E, q4_response->A, q5_response->N when available',
    )
    train.set_defaults(func=cmd_train)

    predict = sub.add_parser('predict', help='score one persona description')
    predict.add_argument('text')
    predict.add_argument('--name', default='')
    predict.add_argument('--model', default='')
    predict.add_argument('--embed-model', default=DEFAULT_EMBED_MODEL)
    predict.add_argument('--normalize', action=argparse.BooleanOptionalAction, default=True)
    predict.set_defaults(func=cmd_predict)

    return parser


def main():
    args = build_parser().parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
