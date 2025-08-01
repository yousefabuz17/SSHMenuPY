PY_FILES := $(wildcard src/sshm_py/**/*.py)

format:
	ruff format $(PY_FILES)

lint:
	ruff check $(PY_FILES)

fix:
	ruff check $(PY_FILES) --fix

unsafe-fix:
	ruff check --fix --unsafe-fixes $(PY_FILES)

ruff_version:
	ruff --version

install_ruff:
	uv pip install ruff