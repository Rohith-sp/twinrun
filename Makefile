PYTHON ?= .venv/bin/python

.PHONY: install test integration image api web eval
install:
	python3 -m venv .venv
	.venv/bin/pip install -e '.[test]'
test:
	$(PYTHON) -m unittest discover -s tests -v
integration:
	TWINRUN_INTEGRATION=1 $(PYTHON) -m unittest discover -s tests -v
image:
	docker build -t twinrun-runtime:local .
api:
	$(PYTHON) -m twinrun serve
web:
	cd web && npm run dev
eval:
	$(PYTHON) -m twinrun eval --output eval/results $(EVAL_FLAGS)
