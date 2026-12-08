# Training Dataset Directory

No synthetic training data is stored or generated here.

Place your selected **genuine labeled product review CSV dataset** in this folder (for example `ml/data/reviews_dataset.csv`), then run:

```powershell
python ml/train.py --data ml/data/reviews_dataset.csv --text-col review_text --label-col sentiment
```

### Supported Labels
- Text sentiment labels: `positive`, `negative`, `neutral` (case-insensitive)
- Numeric star ratings (`1`–`5`): automatically mapped (`1–2 -> negative`, `3 -> neutral`, `4–5 -> positive`)
