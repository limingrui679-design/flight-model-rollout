PYTHON ?= python
.PHONY: verify reproduce sources analyze
verify:
	$(PYTHON) -B product/validation/replication/test_download.py
	$(PYTHON) -m tools.verify
	$(PYTHON) -m tools.verify --q4 --model confirmation/artifacts/model.json --out confirmation/results
reproduce:
	$(PYTHON) -m tools.reproduce
sources:
	$(PYTHON) -m tools.download
	$(PYTHON) -m tools.extract
	$(PYTHON) -m tools.download --q4
	$(PYTHON) -m tools.extract --q4
analyze:
	$(PYTHON) -m tools.train
	$(PYTHON) -m tools.replay
	$(PYTHON) -m tools.plot
	$(PYTHON) -m tools.train --robust --out confirmation/artifacts
	$(PYTHON) -m tools.replay --q4 --model confirmation/artifacts/model.json --out confirmation/results
	$(PYTHON) -m tools.plot --out confirmation/results
	$(PYTHON) -m tools.confirmation
