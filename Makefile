PYTHON ?= .venv/bin/python

.PHONY: install test integration image api web eval demo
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
demo:
	@echo "== One-shot Gemini (B0), recorded output =="
	-$(PYTHON) -m twinrun verify samples/m1_interest/program.cbl --copybooks samples/m1_interest/copybooks \
		--inputs samples/m1_interest/inputs --candidate tests/fixtures/m1_b0_gemini.py --no-mutation
	@echo
	@echo "== TwinRun translation on cobol_rt, recorded output =="
	$(PYTHON) -m twinrun verify samples/m1_interest/program.cbl --copybooks samples/m1_interest/copybooks \
		--inputs samples/m1_interest/inputs --candidate tests/fixtures/m1_twinrun_gemini.py --no-mutation
