# Personality Dataset Options

The tiny trainer in `train_personality_model.py` expects rows with:

- one text column, usually `text`, `description`, or a combined free-response field
- five trait score columns: `O`, `C`, `E`, `A`, `N`

In this app, `N` means Neuroticism, where 100 is more anxious/stress-reactive
and 1 is more calm/stable. This now matches common Big Five datasets.

## Best starting points

1. Personality Traits from Text Data
   https://www.kaggle.com/datasets/sajinpj/personality-traits-from-text-data

   This appears closest to the app feature: text-based behavioral descriptions
   mapped to Big Five scores. Start here if the license and columns fit.

2. Personality Trait & Categories Based on Big Five
   https://www.kaggle.com/datasets/hassan1212/personality-trait-and-categories-based-on-big-five

   Free-response answers to five descriptive questions with Big Five scores.
   This matches `data/openpersonality.csv`; the trainer can automatically
   concatenate `q1_response` through `q5_response`.

3. AI & Career Personality Traits (OCEAN Mapping)
   https://www.kaggle.com/datasets/nitinsen001/ai-and-career-personality-traits-ocean-mapping

   CC0 career-role rows with OCEAN scores. Useful as supplemental data, but
   narrow because it is career-profile oriented rather than general personality.

4. Big Five Personality Test
   https://www.kaggle.com/datasets/tunguz/big-five-personality-test/data

   Large Open Psychometrics questionnaire dataset. Great for psychometric scoring
   experiments, less direct for persona-text training unless you convert item
   responses into text descriptions.

5. International Personality Item Pool
   https://ipip.ori.org/

   Public-domain item pool and scoring keys. Use this for validated questionnaire
   wording or synthetic prompt generation, not as a ready-made text-to-score
   training table by itself.

## Commands

Create a smoke-test starter CSV:

```powershell
python train_personality_model.py seed --out data\personality_seed.csv
```

Train on a real dataset:

```powershell
ollama pull nomic-embed-text
python train_personality_model.py train data\openpersonality.csv --backend ollama-embed --neighbors 3
```

Try a prediction:

```powershell
python train_personality_model.py predict "calm, meticulous analyst who likes evidence and careful tradeoffs"
```

The dashboard automatically uses `models/personality_tfidf_ridge.joblib` when it
exists. If it does not exist, the app falls back to Ollama.

For `openpersonality.csv`, the dashboard also normalizes a short user prompt into
the dataset's five-question shape before scoring:

- `q1_response` -> `O`
- `q2_response` -> `C`
- `q3_response` -> `E`
- `q4_response` -> `A`
- `q5_response` -> `N`
