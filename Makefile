# Repo conveniences. `make test` is the one-command way to run the add-on's
# test-suite: it installs the test dependencies and runs unittest discovery from
# the right directory (the suite must run from ha_agents/ so testlib is
# importable; dotted module names like `python3 -m unittest tests.test_login_url`
# do not work). Run a single module with `make test P=test_login_url.py`.

PYTHON ?= python3
P ?= test_*.py

.PHONY: test deps

deps:
	$(PYTHON) -m pip install -q -r ha_agents/tests/requirements.txt

test: deps
	cd ha_agents && $(PYTHON) -m unittest discover -s tests -p "$(P)"
