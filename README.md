# BTC Agents — Application Desktop MT5

Application desktop Windows (.exe) en français avec 6 agents de trading (Data, Analyste, Stratège, Risque avec veto, Exécuteur, Auditeur) connectée à MetaTrader 5.

## Règles de risque intégrées
- 0,25 % de risque par trade
- Arrêt automatique à -2 % / jour ou 3 pertes consécutives
- Levier maximal : 3x
- Mode `reel` verrouillé tant que la validation n'est pas atteinte

## Lancer en local (Windows)
```bash
pip install -r requirements.txt
python -m src.ui.app
```

## Lancer les tests
```bash
pytest -q
```

## Publier le `.exe` via GitHub Actions
```bash
git tag v1.0.0
git push origin v1.0.0
```
