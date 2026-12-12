PYTHON ?= .venv/bin/python

.PHONY: install test integration image api web eval demo dashboard-data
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

# Recorded runs for the dashboard (web/public/demo). Needs Docker and the runtime image; no API calls.
DASH = out/dashboard-src
dashboard-data:
	rm -rf $(DASH)
	mkdir -p $(DASH)/b0-seeds $(DASH)/b0-generated $(DASH)/twinrun-generated
	echo '{"module":"m1_interest","candidate":"B0","corpus":"seeds"}' > $(DASH)/b0-seeds/dashboard.json
	echo '{"module":"m1_interest","candidate":"B0","corpus":"generated"}' > $(DASH)/b0-generated/dashboard.json
	echo '{"module":"m1_interest","candidate":"twinrun","corpus":"generated"}' > $(DASH)/twinrun-generated/dashboard.json
	-$(PYTHON) -m twinrun verify samples/m1_interest/program.cbl --copybooks samples/m1_interest/copybooks --inputs samples/m1_interest/inputs \
		--candidate tests/fixtures/m1_b0_gemini.py --no-generate-inputs --output $(DASH)/b0-seeds
	-$(PYTHON) -m twinrun verify samples/m1_interest/program.cbl --copybooks samples/m1_interest/copybooks --inputs samples/m1_interest/inputs \
		--candidate tests/fixtures/m1_b0_gemini.py --output $(DASH)/b0-generated
	-$(PYTHON) -m twinrun verify samples/m1_interest/program.cbl --copybooks samples/m1_interest/copybooks --inputs samples/m1_interest/inputs \
		--candidate tests/fixtures/m1_twinrun_gemini.py --output $(DASH)/twinrun-generated
	$(PYTHON) scripts/build_dashboard_data.py
