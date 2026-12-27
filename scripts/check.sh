set -eu
: "${GX_PYTHON:?provide the GX environment Python}"
python -m coverage run --source=governance -m pytest -q tests
python -m scripts.fixture
python -m coverage run --append --source=governance -m governance.batch .local/fixture/events .local/fixture/registry.json .local/fixture/test.key .local/release --expected 1000
python -m coverage run --append --source=governance -m governance.scale --users 100000 > scale.json
cat scale.json
"$GX_PYTHON" -m coverage run --append --source=governance -m governance.quality scale.json
python -m coverage report -m --fail-under=95
