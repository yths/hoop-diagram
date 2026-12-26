# Contributing
Install the package with its development dependencies:
```
pip install -e ".[dev]"
```
Run the checks that are also run by continuous integration:
```
pytest
ruff check .
ruff format --check .
mypy
```
The diagrams in the README are regenerated with:
```
python scripts/generate_assets.py
```
