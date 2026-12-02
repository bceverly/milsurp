# =============================================================================
# Milsurp Monitor
#
# Run `make` with no arguments for the list of targets.
# =============================================================================

SHELL       := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c

PYTHON      ?= python3
VENV        := .venv
VENV_PY     := $(VENV)/bin/python
VENV_PIP    := $(VENV)/bin/pip
PID_FILE    := .server.pid
PORT_FILE   := .milsurp-dev-port
LOG_FILE    := server.log
SHOTS_DIR   := images

# Dev mode: the config file is looked for in the repo root first, the database
# lives in the repo root, and the port is chosen dynamically.
export MILSURP_ENV := dev

.DEFAULT_GOAL := help

# -----------------------------------------------------------------------------
# Help — `make` with no target prints this.
#
# Targets are documented with a `## description` comment on the target line and
# grouped by `##@ Section` headers, so the list below can never drift out of
# sync with the targets that actually exist.
# -----------------------------------------------------------------------------
.PHONY: help
help:
	@printf '\n  \033[1;97mMilsurp Monitor\033[0m — military surplus listing tracker\n'
	@printf '  \033[2mUsage: make <target>\033[0m\n'
	@awk 'BEGIN {FS = ":.*##"} \
		/^##@/ { printf "\n  \033[1;94m%s\033[0m\n", substr($$0, 5); next } \
		/^[a-zA-Z0-9_-]+:.*?##/ { printf "    \033[96m%-18s\033[0m %s\n", $$1, $$2 } \
	' $(MAKEFILE_LIST)
	@printf '\n  \033[2mFirst time? Run: make install-dev && make init && make start\033[0m\n\n'

##@ Setup

.PHONY: install-dev
install-dev: ## Create .venv, install every dev dependency, scanner and system package
	@scripts/install-dev.sh

$(VENV_PY):
	@echo "No virtualenv found — run 'make install-dev' first." >&2
	@exit 1

.PHONY: install
install: $(VENV_PY) frontend/node_modules ## Install app dependencies only (no system packages)
	@$(VENV_PIP) install --quiet -r backend/requirements.txt
	@echo "Dependencies installed."

frontend/node_modules: frontend/package.json
	@cd frontend && npm install --no-audit --no-fund
	@touch frontend/node_modules

.PHONY: secrets
secrets: $(VENV_PY) ## Generate security secrets and write them into config.yaml
	@$(VENV_PY) backend/cli.py secrets

.PHONY: config
config: ## Copy config.yaml.sample to config.yaml (dev), if absent
	@if [ -f config.yaml ]; then \
		echo "config.yaml already exists — leaving it alone."; \
	else \
		cp config.yaml.sample config.yaml; \
		chmod 600 config.yaml; \
		echo "Created config.yaml (mode 600, gitignored)."; \
		echo "Edit it — at minimum set security.* and admin.password."; \
		echo "Run 'make secrets' for real secret values."; \
	fi

##@ Database

.PHONY: migrate
migrate: $(VENV_PY) ## Create or upgrade the database to the newest schema
	@$(VENV_PY) scripts/dbupdate.py

.PHONY: migrate-status
migrate-status: $(VENV_PY) ## Show the current and pending schema revisions
	@$(VENV_PY) scripts/dbupdate.py --status

.PHONY: checkpoint
checkpoint: ## Fold the write-ahead log back in and give its disk back (safe any time)
	@scripts/checkpoint-wal.sh --verbose

.PHONY: db-import
db-import: $(VENV_PY) ## Copy the SQLite database into the configured PostgreSQL one (from=FILE, force=1, dry=1)
	@$(VENV_PY) scripts/sqlite-to-postgres.py \
		$(if $(from),--from "$(from)") $(if $(force),--force) $(if $(dry),--dry-run)

.PHONY: migration
migration: $(VENV_PY) ## Create a new migration: make migration m="add widget"
	@if [ -z "$(m)" ]; then echo 'Usage: make migration m="what changed"' >&2; exit 1; fi
	@$(VENV)/bin/alembic -c backend/alembic.ini revision --autogenerate -m "$(m)"

.PHONY: init
init: migrate ## Set up the database, seed the site list and the admin account
	@$(VENV_PY) backend/cli.py init

.PHONY: passwd
passwd: $(VENV_PY) ## Set a user's password: make passwd user=admin
	@$(VENV_PY) backend/cli.py passwd "$(or $(user),admin)"

##@ Run

.PHONY: start
start: install migrate frontend/dist/index.html ## Rebuild the UI and (re)start the app
	@# Always stop first, so `make start` is a restart rather than a no-op when
	@# something is already running. The frontend is rebuilt by the
	@# frontend/dist/index.html prerequisite above whenever its sources change.
	@# The URL is only printed once /api/health answers: run.py writes the port
	@# file before uvicorn binds, so the file alone is not a readiness signal.
	@$(MAKE) --no-print-directory stop
	@# With the app stopped the write-ahead log can be folded back in and its
	@# file emptied. Automatic checkpoints are PASSIVE and leave the file at its
	@# high-water mark, which is the right trade while running and the wrong one
	@# for a 36MB log against a 17MB database. Silent when there is nothing to do.
	@scripts/checkpoint-wal.sh
	@rm -f $(PORT_FILE)
	@nohup $(VENV_PY) backend/run.py > $(LOG_FILE) 2>&1 & \
		echo $$! > $(PID_FILE)
	@for i in $$(seq 1 60); do [ -s $(PORT_FILE) ] && break; sleep 0.25; done; \
		PORT=$$(cat $(PORT_FILE) 2>/dev/null || echo '?'); \
		if [ "$$PORT" = '?' ]; then \
			printf '\n  \033[1;91m✗ The app did not start. Last lines of %s:\033[0m\n\n' "$(LOG_FILE)"; \
			tail -20 $(LOG_FILE); \
			exit 1; \
		fi; \
		for i in $$(seq 1 80); do \
			curl -sf "http://127.0.0.1:$$PORT/api/health" >/dev/null 2>&1 && break; \
			sleep 0.25; \
		done; \
		if ! curl -sf "http://127.0.0.1:$$PORT/api/health" >/dev/null 2>&1; then \
			printf '\n  \033[1;91m✗ Port %s was chosen but the app is not answering. Last lines of %s:\033[0m\n\n' "$$PORT" "$(LOG_FILE)"; \
			tail -20 $(LOG_FILE); \
			exit 1; \
		fi; \
		printf '\n  \033[1;92m▲ Milsurp Monitor is running\033[0m\n'; \
		printf '    \033[1;96mhttp://localhost:%s\033[0m\n' "$$PORT"; \
		printf '    \033[2mPID %s · logs: %s · stop: make stop\033[0m\n\n' "$$(cat $(PID_FILE))" "$(LOG_FILE)"

.PHONY: stop
stop: ## Stop the app
	@# Say what is about to be interrupted. A Royal Tiger scan is a quarter of
	@# an hour of a vendor's bandwidth, and `make start` stops first, so
	@# restarting the app used to kill one silently. Only asks on a terminal;
	@# set FORCE=1 to skip the prompt in a script.
	@if [ -f $(PID_FILE) ] && kill -0 "$$(cat $(PID_FILE))" 2>/dev/null; then \
		if ! $(VENV_PY) backend/cli.py running-scans --quiet 2>/dev/null; then \
			printf '\n  \033[1;93m! A scan is in flight:\033[0m\n'; \
			$(VENV_PY) backend/cli.py running-scans --quiet 2>/dev/null || true; \
			printf '    \033[2mWhatever it has already reconciled is saved; the rest is re-scraped\n'; \
			printf '    next run. Wait for it to finish to avoid re-fetching the remainder.\033[0m\n\n'; \
			if [ -t 0 ] && [ -z "$(FORCE)" ]; then \
				printf '  Stop anyway? [y/N] '; read -r reply; \
				case "$$reply" in [yY]*) ;; *) echo "  Left running."; exit 1;; esac; \
			fi; \
		fi; \
	fi
	@if [ -f $(PID_FILE) ] && kill -0 "$$(cat $(PID_FILE))" 2>/dev/null; then \
		PID=$$(cat $(PID_FILE)); \
		kill "$$PID" 2>/dev/null || true; \
		for i in $$(seq 1 40); do kill -0 "$$PID" 2>/dev/null || break; sleep 0.25; done; \
		if kill -0 "$$PID" 2>/dev/null; then \
			kill -9 "$$PID" 2>/dev/null || true; \
			echo "Stopped (PID $$PID, forced)."; \
		else \
			echo "Stopped (PID $$PID)."; \
		fi; \
	elif [ -f $(PID_FILE) ]; then \
		echo "Not running (stale PID file removed)."; \
	fi; \
	rm -f $(PID_FILE) $(PORT_FILE)

.PHONY: restart
restart: start ## Restart the app (an alias for start, which now stops first)

.PHONY: status
status: ## Report whether the app is running, and on which port
	@if [ -f $(PID_FILE) ] && kill -0 "$$(cat $(PID_FILE))" 2>/dev/null; then \
		echo "Running (PID $$(cat $(PID_FILE))) at http://localhost:$$(cat $(PORT_FILE) 2>/dev/null)"; \
	else \
		echo "Not running."; \
	fi

.PHONY: logs
logs: ## Follow the application log
	@tail -f $(LOG_FILE)

.PHONY: dev
dev: ## Run the backend and the Vite dev server with hot reload (foreground)
	@scripts/dev.sh

frontend/dist/index.html: frontend/node_modules $(shell find frontend/src frontend/public -type f 2>/dev/null)
	@cd frontend && npm run build

.PHONY: build-frontend
build-frontend: frontend/node_modules ## Build the production UI bundle
	@cd frontend && npm run build

##@ Scraping

.PHONY: photos
photos: $(VENV_PY) ## Download queued photos without re-scraping (make photos limit=2000)
	@if [ -n "$(limit)" ]; then \
		$(VENV_PY) backend/cli.py fetch-photos --limit "$(limit)"; \
	else \
		$(VENV_PY) backend/cli.py fetch-photos; \
	fi

.PHONY: prune-images
prune-images: $(VENV_PY) ## Delete image files no listing references any more
	@$(VENV_PY) backend/cli.py prune-images

.PHONY: canary
canary: $(VENV_PY) ## Check every shop still answers and still parses (exit 1 if not)
	@$(VENV_PY) backend/cli.py canary $(if $(site),--site "$(site)",) \
		$(if $(all),--all,) $(if $(skip_browser),--skip-browser,)

.PHONY: photos-retry
photos-retry: $(VENV_PY) ## Try photos that were given up on after repeated failures
	@$(VENV_PY) backend/cli.py fetch-photos --retry-failed $(if $(limit),--limit "$(limit)",)

.PHONY: reclassify
reclassify: $(VENV_PY) ## Re-derive kind/caliber/country/maker for stored listings (recompute=1 to overwrite, not just fill; fields=caliber to scope that)
	@$(VENV_PY) backend/cli.py reclassify $(if $(recompute),--recompute,) $(if $(fields),--fields "$(fields)",)

.PHONY: refetch-details
refetch-details: $(VENV_PY) ## Re-read product pages next scan (default: descriptions that are markup; site=SLUG, all=1, dry=1)
	@$(VENV_PY) backend/cli.py refetch-details $(if $(site),--site "$(site)",) $(if $(all),--all,) $(if $(dry),--dry-run,)

.PHONY: scan
scan: $(VENV_PY) ## Scan every enabled site now (or one: make scan site=empire-arms; add dry=1 to store nothing)
	@if [ -n "$(site)" ] && [ -n "$(dry)" ]; then \
		$(VENV_PY) backend/cli.py scan --site "$(site)" --dry-run --limit "$${limit:-10}"; \
	elif [ -n "$(site)" ]; then \
		$(VENV_PY) backend/cli.py scan --site "$(site)"; \
	else \
		$(VENV_PY) backend/cli.py scan; \
	fi

.PHONY: sites
sites: $(VENV_PY) ## List sites, their schedules and last scan
	@$(VENV_PY) backend/cli.py sites

.PHONY: digest
digest: $(VENV_PY) ## Send any email digests that are due
	@$(VENV_PY) backend/cli.py digest

##@ Armory (the canonical manufacturers, models and calibers)

#: The shipped armory, versioned in this repository. `armory-export` writes
#: straight over it, because the point of keeping it under version control is
#: that the diff is reviewable before it is committed. Nothing is at risk if
#: the result is wrong: discard the change.
ARMORY_FILE := backend/app/seed/armory.yaml

.PHONY: armory-seed
armory-seed: $(VENV_PY) ## Add shipped manufacturers/models/calibers, all awaiting approval
	@$(VENV_PY) backend/cli.py armory seed

.PHONY: armory-discover
armory-discover: $(VENV_PY) ## Propose armory rows from every stored listing (scans do their own)
	@$(VENV_PY) backend/cli.py armory discover

.PHONY: armory-export
armory-export: $(VENV_PY) ## Write this database's armory over the shipped file, to review and commit
	@$(VENV_PY) backend/cli.py armory export --file $(ARMORY_FILE)

.PHONY: armory-sync
armory-sync: $(VENV_PY) ## Preview what the shipped armory file would change here; changes nothing
	@$(VENV_PY) backend/cli.py armory sync --file $(ARMORY_FILE)

.PHONY: armory-apply
armory-apply: $(VENV_PY) ## Carry out what armory-sync previewed (add prune=1 to also delete)
	@$(VENV_PY) backend/cli.py armory sync --file $(ARMORY_FILE) --apply $(if $(prune),--prune,)

##@ Quality

.PHONY: lint
lint: ## Format with black, then run every linter (fails on any finding)
	@scripts/lint.sh

.PHONY: lint-fix
lint-fix: ## Auto-fix what the linters can fix, then re-check
	@scripts/lint.sh --fix

.PHONY: test
test: test-backend test-frontend ## Run backend + frontend tests with coverage gates

.PHONY: test-postgres
test-postgres: $(VENV_PY) ## Run the schema tests against a real PostgreSQL (uses <your database>_test)
	@url="$(MILSURP_TEST_POSTGRES_URL)"; \
	if [ -z "$$url" ]; then url="$$($(VENV_PY) scripts/test-postgres-url.py)" || exit 1; fi; \
	echo "Target: $$(echo "$$url" | sed 's,//[^@]*@,//,')"; \
	MILSURP_TEST_POSTGRES_URL="$$url" \
		$(VENV_PY) -m pytest backend/tests/test_database_portability.py -q --no-cov

.PHONY: test-backend
test-backend: $(VENV_PY) ## Run the pytest suite (fails under 83% coverage)
	@scripts/test-backend.sh

.PHONY: test-frontend
test-frontend: frontend/node_modules ## Run the Playwright suite (fails under 77% coverage)
	@scripts/test-frontend.sh

.PHONY: test-visual
test-visual: frontend/node_modules ## Compare each main page with its baseline image (needs Docker)
	@scripts/test-visual.sh $(ARGS)

.PHONY: test-visual-update
test-visual-update: frontend/node_modules ## Rewrite the visual baselines after an intended change
	@scripts/test-visual.sh --update-snapshots $(ARGS)

.PHONY: coverage
coverage: ## Regenerate the README coverage badges from the last test run
	@$(VENV_PY) scripts/coverage_badges.py

.PHONY: security
security: ## Run the same security scanners CI runs, locally
	@scripts/security.sh

.PHONY: lucky13
lucky13: $(VENV_PY) ## Check for MITRE's "Lucky 13" unforgivable vulnerabilities (Christey, 2007)
	@scripts/test-backend.sh tests/test_lucky13.py --no-cov -q

.PHONY: install-hooks
install-hooks: ## Install the git pre-commit / pre-push hooks
	@scripts/install-hooks.sh

##@ Packaging

# The Debian package is built offline, because a Launchpad builder has no
# network. That makes `vendor` and `build-frontend` prerequisites rather than
# conveniences: whatever is not in the source package cannot be fetched.

.PHONY: installer
installer: vendor build-frontend ## Build the installable .deb from scratch (vendor + build)
	@scripts/build-deb.sh

.PHONY: vendor
vendor: ## Download runtime dependencies as wheels for the offline package build
	@scripts/vendor-wheels.sh

.PHONY: deb
deb: vendor build-frontend ## Alias for `installer`
	@scripts/build-deb.sh

.PHONY: installer-test
installer-test: ## Install the built .deb in a throwaway container and check it works
	@scripts/test-installer.sh

.PHONY: record-fixtures
record-fixtures: $(VENV_PY) ## Re-record vendor pages for the scraper tests (touches the network)
	@echo "This is the one target that fetches from vendor sites. SITE=<slug> for one."
	@$(VENV_PY) scripts/record-fixtures.py $${SITE:---all}

.PHONY: deb-source
deb-source: vendor build-frontend ## Build the signed source package for a Launchpad upload
	@scripts/build-deb.sh --source

.PHONY: deb-sbuild
deb-sbuild: vendor build-frontend ## Build in a clean offline chroot, as Launchpad does
	@scripts/build-deb.sh --sbuild

.PHONY: deb-clean
deb-clean: ## Remove packaging build output
	@rm -rf debian/milsurp debian/.debhelper debian/files debian/changelog
	@rm -f debian/milsurp.service debian/milsurp.milsurp-prune.service debian/milsurp.milsurp-prune.timer
	@rm -f debian/*.substvars debian/*.debhelper.log debian/debhelper-build-stamp
	@rm -rf vendor
	@rm -f ../milsurp_*.deb ../milsurp_*.changes ../milsurp_*.buildinfo \
	      ../milsurp_*.dsc ../milsurp_*.tar.* 2>/dev/null || true
	@echo "Packaging artifacts removed."

##@ Release

.PHONY: release
release: ## Bump the version, tag it and push (make release VERSION=1.2.3.4)
	@scripts/release.sh

# make release without the lint, and past the pre-push hook; the Release
# workflow still waits for CI and the security scan to pass on the commit
# before it publishes.
.PHONY: force-release
force-release: ## make release, linting nothing here first (make force-release VERSION=1.2.3.4)
	@MILSURP_FORCE_RELEASE=1 scripts/release.sh

##@ Documentation

.PHONY: screenshots
screenshots: ## Capture README screenshots into images/ with Playwright
	@scripts/screenshots.sh

##@ Housekeeping

.PHONY: clean
clean: stop ## Remove build output, caches and virtualenvs
	@rm -rf frontend/dist frontend/node_modules frontend/.nyc_output frontend/coverage
	@rm -rf $(VENV) .venv-semgrep .pytest_cache .ruff_cache .coverage htmlcov coverage.xml
	@rm -f $(LOG_FILE) $(PID_FILE) $(PORT_FILE)
	@find . -type d -name __pycache__ -not -path './.git/*' -prune -exec rm -rf {} + 2>/dev/null || true
	@echo "Cleaned build artifacts. The database and image store were left alone."

.PHONY: clean-data
clean-data: ## DESTRUCTIVE — delete the dev database and downloaded photos
	@printf 'This deletes milsurp.db and every downloaded photo. Type YES to confirm: '; \
	read -r reply; \
	if [ "$$reply" = "YES" ]; then \
		rm -f milsurp.db milsurp.db-wal milsurp.db-shm; \
		rm -rf data/images; \
		echo "Deleted."; \
	else \
		echo "Aborted."; \
	fi
