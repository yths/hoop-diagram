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
`pytest` also measures coverage and fails below the threshold in `pyproject.toml`. To run lint, format and type checks before every commit:
```
pre-commit install
```
The tests in `tests/test_snapshots.py` compare rendered diagrams with the reference diagrams in `tests/snapshots`. After an intended change of the rendering, review the new diagrams and update the references:
```
pytest --update-snapshots
```
The diagrams in the README are regenerated with:
```
python scripts/generate_assets.py
```
