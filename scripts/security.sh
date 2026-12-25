#!/usr/bin/env bash
#
# Run the same security scanners CI runs, locally.
#
#   make security
#
# Covers: semgrep (rule-based SAST), Snyk (dependency CVEs), pip-audit / npm
# audit (dependency CVEs without a Snyk account), gitleaks (committed secrets),
# and the local configuration checks.
#
# Not bandit, and not MITRE's "Lucky 13" (backend/tests/test_lucky13.py): each
# runs in one place, not two (2026-10-14). bandit is in `make lint` -- the
# pre-push hook and CI's Lint job -- and the Lucky 13 are in `make
# test-backend`, CI's Unit tests on every Python; `make lucky13` runs them
# alone. Running them here as well paid for both twice on every push to main.
#
# Anything not installed is reported as skipped rather than failing the run, so
# this is useful before every one of them is set up. CI installs them all.
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT" || exit 1

VENV="$REPO_ROOT/.venv"
REPORTS="$REPO_ROOT/.security-reports"
mkdir -p "$REPORTS"

FAILURES=()
SKIPPED=()

section() { printf '\n\033[1;94m▸ %s\033[0m\n' "$*"; }
ok()      { printf '  \033[92m✓\033[0m %s\n' "$*"; }
bad()     { printf '  \033[91m✗\033[0m %s\n' "$*"; }
skip()    { printf '  \033[93m-\033[0m %s\n' "$*"; SKIPPED+=("$1"); }
note()    { printf '    \033[2m%s\033[0m\n' "$*"; }

have_venv() { [ -x "$VENV/bin/$1" ]; }

# Used to summarize JSON reports. The virtualenv's interpreter when there is
# one, because that is the copy this project is built against, but any python3
# will do -- nothing here imports from the project.
if have_venv python; then PY="$VENV/bin/python"; else PY="$(command -v python3 || true)"; fi

printf '\n\033[1mSecurity scan\033[0m \033[2m(same tools as CI)\033[0m\n'

# ---------------------------------------------------------------------------
section "semgrep — rule-based static analysis"
# Looked up in its own virtualenv first: `make install-dev` puts semgrep in
# .venv-semgrep (see backend/requirements-semgrep.txt), which is not on PATH,
# so `command -v semgrep` alone said "not installed" about a scanner that was
# sitting right there -- and it skipped silently, which is the thing this
# file's own header promises it does not do. .venv is still tried, for a
# checkout set up before semgrep moved out of it.
SEMGREP=""
if [ -x "$REPO_ROOT/.venv-semgrep/bin/semgrep" ]; then
  SEMGREP="$REPO_ROOT/.venv-semgrep/bin/semgrep"
elif have_venv semgrep; then
  SEMGREP="$VENV/bin/semgrep"
elif command -v semgrep >/dev/null 2>&1; then
  SEMGREP="semgrep"
fi

if [ -n "$SEMGREP" ]; then
  # p/security-audit and p/secrets are the registry rulesets CI uses; the
  # language packs catch framework-specific issues.
  SEMGREP_CONFIGS=(--config=p/security-audit --config=p/secrets --config=p/python --config=p/javascript)

  # semgrep runs a helper, pysemgrep, that it finds on PATH. With .venv-semgrep
  # not on PATH it found a different install -- a pipx copy, 1.177 against the
  # pinned 1.179 -- so a local scan was not the scan CI runs (2026-10-14).
  case "$SEMGREP" in
    */*) PATH="$(dirname "$SEMGREP"):$PATH"; export PATH ;;
  esac

  # **The rules for frameworks this project does not use are left out**, and
  # that is most of the time: the packs expand to about 1,180 rules, and on
  # scan_service.py three quarters of the matching went to Flask, Django,
  # AWS Lambda, serverless and CherryPy taint rules, on Armory.jsx four fifths
  # to Express, hapi, Koa and NestJS -- 647 seconds for 411 files, nearly all
  # of it on the dozen largest. Each family is dropped only while nothing
  # imports it (the Python ones) or depends on it (frontend/package.json), so
  # adding one brings its rules straight back. Rule ids are read from a scan
  # of an empty file, which costs the config download and little else.
  UNUSED=()
  python_unused() {  # <rule family> <import name>
    grep -rqE "^[[:space:]]*(import|from)[[:space:]]+$2\b" backend scripts --include='*.py' \
      || UNUSED+=("$1")
  }
  node_unused() {  # <rule family> <package name>
    grep -q "\"$2\"" frontend/package.json || UNUSED+=("$1")
  }
  python_unused "python\.(tars\.)?flask" flask
  python_unused "python\.(tars\.)?(django|sql_django_db_connection)" django
  python_unused "python\.(tars\.)?cherrypy" cherrypy
  python_unused "python\.(tars\.)?pyramid" pyramid
  python_unused "python\.(tars\.)?(aws-lambda|serverless)" "(aws_lambda_powertools|mangum|chalice)"
  node_unused "javascript\.express" express
  node_unused "javascript\.hapi" "@hapi/hapi"
  node_unused "javascript\.koa" koa
  node_unused "javascript\.nestjs" "@nestjs/core"

  EXCLUDES=()
  if [ ${#UNUSED[@]} -gt 0 ] && [ -n "$PY" ]; then
    EMPTY="$REPORTS/semgrep-empty.py"
    : > "$EMPTY"
    "$SEMGREP" "${SEMGREP_CONFIGS[@]}" --quiet --metrics=off --time --json \
      --output="$REPORTS/semgrep-rules.json" "$EMPTY" >/dev/null 2>&1 || true
    PATTERN="^($(IFS='|'; echo "${UNUSED[*]}"))\."
    while IFS= read -r rule; do
      [ -n "$rule" ] && EXCLUDES+=(--exclude-rule "$rule")
    done < <("$PY" - "$REPORTS/semgrep-rules.json" "$PATTERN" <<'PYEOF'
import json, re, sys
try:
    rules = json.load(open(sys.argv[1]))["time"]["rules"]
except (OSError, ValueError, KeyError):
    raise SystemExit
pattern = re.compile(sys.argv[2])
for rule in rules:
    rule_id = rule["id"] if isinstance(rule, dict) else rule
    if pattern.match(rule_id):
        print(rule_id)
PYEOF
)
    rm -f "$EMPTY"
    note "$((${#EXCLUDES[@]} / 2)) rules left out for frameworks nothing here uses"
  fi

  if "$SEMGREP" "${SEMGREP_CONFIGS[@]}" "${EXCLUDES[@]}" \
             --error --quiet --metrics=off \
             --exclude=node_modules --exclude=.venv --exclude=dist \
             --json --output="$REPORTS/semgrep.json" . >/dev/null 2>&1; then
    ok "no issues"
  else
    bad "findings — see $REPORTS/semgrep.json"
    # Read the report back rather than scanning a second time. The old line
    # re-ran bare `semgrep` — not "$SEMGREP" — and the lookup above exists
    # precisely because the scanner is normally in .venv/bin and not on PATH,
    # so in CI it printed nothing at all under the word "findings". A failure
    # you cannot act on without checking the branch out yourself is barely a
    # failure report. The re-run also dropped p/python and p/javascript, so a
    # finding from either pack would have printed an empty list.
    if [ -n "$PY" ]; then
      "$PY" - "$REPORTS/semgrep.json" <<'PYEOF' | head -40
import json, sys
try:
    results = json.load(open(sys.argv[1]))["results"]
except (OSError, ValueError, KeyError):
    print("    (report unreadable)")
    raise SystemExit
for f in results:
    rule = f["check_id"].rsplit(".", 1)[-1]
    print(f"    {f['path']}:{f['start']['line']}  {rule}")
    print("      " + " ".join(f["extra"]["message"].split())[:150])
PYEOF
    else
      note "no python3 to summarize the report with; read the JSON directly."
    fi
    FAILURES+=("semgrep")
  fi
else
  skip "semgrep not installed"
  note "pip install semgrep   (or: brew install semgrep)"
fi

# ---------------------------------------------------------------------------
section "Snyk — dependency vulnerabilities"
if command -v snyk >/dev/null 2>&1; then
  if [ -z "${SNYK_TOKEN:-}" ] && [ ! -f "$HOME/.config/configstore/snyk.json" ]; then
    skip "snyk installed but not authenticated"
    note "run 'snyk auth', or export SNYK_TOKEN"
  else
    # Snyk's exit codes carry three different meanings and they must not be
    # collapsed: 0 is clean, 1 is "vulnerabilities found", anything else is
    # "the scan did not run". Treating them all as failure reported
    # "vulnerabilities found" while the report beside it said ok:true with
    # none — which is worse than no scan, because it teaches you to ignore it.
    SNYK_VULNS=0
    SNYK_BROKEN=0

    # --command points Snyk at this project's interpreter. Without it the pip
    # scanner cannot resolve our unpinned ranges and exits 2 with
    # SNYK-OS-PYTHON-0013, "Missing required packages".
    # Each ecosystem says how it did on its own line. These used to print
    # "Python:" and "Node:" with the result discarded to /dev/null and nothing
    # after the colon, which was invisible while the whole section was being
    # skipped for want of a token. With two scans behind one summary, "found
    # vulnerabilities" that does not say which half found them is a report you
    # have to go and re-run to act on.
    snyk_verdict() {
      case "$1" in
        0) printf 'clean\n' ;;
        1) printf 'vulnerabilities\n'; SNYK_VULNS=1 ;;
        *) printf 'did not run\n';    SNYK_BROKEN=1 ;;
      esac
    }

    printf '  Python: '
    snyk test --file=backend/requirements.txt --package-manager=pip \
      --command="$VENV/bin/python" \
      --severity-threshold=high --json-file-output="$REPORTS/snyk-python.json" \
      >/dev/null 2>&1
    snyk_verdict $?

    printf '  Node:   '
    (cd frontend && snyk test --severity-threshold=high \
      --json-file-output="$REPORTS/snyk-node.json" >/dev/null 2>&1)
    snyk_verdict $?

    if [ "$SNYK_VULNS" = "1" ]; then
      bad "vulnerabilities found — see $REPORTS/snyk-*.json"
      FAILURES+=("snyk")
    elif [ "$SNYK_BROKEN" = "1" ]; then
      skip "snyk could not complete — see $REPORTS/snyk-*.json"
      note "this is a scan that did not run, not a clean result"
    else
      ok "no high-severity vulnerabilities"
    fi
  fi
else
  skip "snyk not installed"
  note "npm install -g snyk && snyk auth"
fi

# ---------------------------------------------------------------------------
section "pip-audit / npm audit — dependency CVEs"
# These need no account, so they are the fallback when Snyk is unavailable.
AUDIT_FAILED=0

# Python advisories with no fixed release to move to, excused until a date, as
# ID:last-day-excused, the same rule as NPM_AUDIT_EXCEPTIONS below: each lapses
# on its own and the scan fails again, saying why.
#
# CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9, Pillow ImageMath INT32_MIN / -1 crash
# (added 2026-12-25): 13.0.0, the newest, is affected and the advisory names no
# fix. It is reached only through ImageMath divide or modulo, which nothing
# here calls. Drop it once Pillow ships a fixed release.
PIP_AUDIT_EXCEPTIONS=(
  "CVE-2026-137940:2027-01-31"
)
PIP_AUDIT_IGNORES=()
TODAY=$(date -u +%F)
for exception in "${PIP_AUDIT_EXCEPTIONS[@]}"; do
  id=${exception%%:*}
  until_day=${exception#*:}
  if [[ "$TODAY" > "$until_day" ]]; then
    note "pip-audit exception $id lapsed on $until_day — it counts again"
  else
    PIP_AUDIT_IGNORES+=(--ignore-vuln "$id")
    note "pip-audit: $id excused until $until_day (see scripts/security.sh)"
  fi
done

if have_venv pip-audit; then
  if "$VENV/bin/pip-audit" -r backend/requirements.txt --desc off \
       "${PIP_AUDIT_IGNORES[@]}" 2>/dev/null; then
    ok "pip-audit: no known vulnerabilities beyond the dated exceptions"
  else
    bad "pip-audit found vulnerable Python packages"
    AUDIT_FAILED=1
  fi
else
  skip "pip-audit not installed (pip install pip-audit)"
fi

# Advisories with no fixed release to move to, excused until a date, each as
# GHSA-id:last-day-excused. Keep the list short and the reason beside each one.
# An exception with no end date is how a scan stops meaning anything, so these
# lapse on their own and the scan fails again, saying why.
#
# GHSA-fc5q-39xc-vjpf, picomatch ReDoS (added 2026-11-17): every release through
# 4.0.7, the newest, is affected, so there is nothing to upgrade to. It is
# reached only through vite at build time, with glob patterns from our own
# config, and none of it ships to the browser. Drop it once picomatch has a fix.
NPM_AUDIT_EXCEPTIONS=(
  "GHSA-fc5q-39xc-vjpf:2026-12-15"
)

if [ -d frontend/node_modules ]; then
  if (cd frontend && npm audit --audit-level=high) >"$REPORTS/npm-audit.txt" 2>&1; then
    ok "npm audit: no high-severity vulnerabilities"
  # `npm audit` exits non-zero for "you have vulnerabilities" and *also* for
  # "I could not reach the registry", and the two mean opposite things. Told
  # apart on the message, because the exit code cannot: a flaky network was
  # being reported as "npm audit found vulnerable packages" over a report file
  # that said, in as many words, `audit endpoint returned an error`.
  #
  # Skipped rather than failed, which is what this script already does for a
  # tool it cannot run -- see the header. A scan that cannot reach its data
  # has not found anything, and saying it has is the kind of false alarm that
  # teaches people to ignore the real ones.
  elif grep -qi "audit endpoint returned an error\|ENOTFOUND\|ECONNREFUSED\|ETIMEDOUT\|network" \
         "$REPORTS/npm-audit.txt"; then
    skip "npm audit could not reach the registry — not a finding, try again later"
  # Something high-severity was found. Before failing, check it against the
  # advisories excused until a date (see scripts/npm_audit_exceptions.py): it
  # passes only when every finding traces back to one of those.
  else
    (cd frontend && npm audit --json) >"$REPORTS/npm-audit.json" 2>/dev/null
    if [ -n "$PY" ] && "$PY" scripts/npm_audit_exceptions.py "$REPORTS/npm-audit.json" \
         "${NPM_AUDIT_EXCEPTIONS[@]}" >"$REPORTS/npm-audit-exceptions.txt" 2>&1; then
      ok "npm audit: nothing high-severity beyond the dated exceptions"
      sed 's/^/    /' "$REPORTS/npm-audit-exceptions.txt"
    else
      bad "npm audit found vulnerable packages — see $REPORTS/npm-audit.txt"
      [ -s "$REPORTS/npm-audit-exceptions.txt" ] \
        && sed 's/^/    /' "$REPORTS/npm-audit-exceptions.txt"
      tail -20 "$REPORTS/npm-audit.txt" | sed 's/^/    /'
      AUDIT_FAILED=1
    fi
  fi
else
  skip "frontend/node_modules missing"
fi
[ "$AUDIT_FAILED" = "1" ] && FAILURES+=("dependency-audit")

# ---------------------------------------------------------------------------
section "gitleaks — committed secrets"
GITLEAKS_IMAGE="ghcr.io/gitleaks/gitleaks:latest"

# gitleaks is distributed as a native binary and as a container image, and
# either is a perfectly good way to have it. Both are accepted so that `make
# security` does not silently skip the secret scan just because the tool was
# installed the other way. Paths stay repository-relative because the container
# sees the repo mounted at a different place.
gitleaks_run() {
  if command -v gitleaks >/dev/null 2>&1; then
    gitleaks "$@"
  else
    # --user keeps the report file owned by the invoking user rather than root.
    docker run --rm --user "$(id -u):$(id -g)" \
      -v "$REPO_ROOT:/repo" -w /repo "$GITLEAKS_IMAGE" "$@"
  fi
}

gitleaks_available() {
  command -v gitleaks >/dev/null 2>&1 && return 0
  command -v docker >/dev/null 2>&1 || return 1
  docker image inspect "$GITLEAKS_IMAGE" >/dev/null 2>&1
}

if gitleaks_available; then
  # --no-git scans the working tree, which is what matters before a commit and
  # avoids this script needing to invoke git. The local config.yaml is
  # allowlisted in .gitleaks.toml because it is gitignored by design; the
  # "Local checks" section below is what guards that.
  if gitleaks_run detect --no-git --source . --config .gitleaks.toml \
       --report-path ".security-reports/gitleaks.json" --redact --exit-code 1 >/dev/null 2>&1; then
    ok "no secrets detected"
  else
    bad "possible secrets found — see $REPORTS/gitleaks.json"
    note "gitleaks reads the working tree, not git — check the path before the match"
    FAILURES+=("gitleaks")
  fi
else
  skip "gitleaks not installed"
  note "run 'make install-dev', or: docker pull $GITLEAKS_IMAGE"
fi

# ---------------------------------------------------------------------------
section "Local checks"
# The one mistake that would actually leak credentials from this repo.
if [ -f config.yaml ]; then
  PERMS="$(stat -c '%a' config.yaml 2>/dev/null || stat -f '%Lp' config.yaml 2>/dev/null)"
  if [ "$PERMS" = "600" ]; then
    ok "config.yaml is mode 600"
  else
    bad "config.yaml is mode $PERMS — it holds SMTP credentials and secrets"
    note "fix with: chmod 600 config.yaml"
    FAILURES+=("config-permissions")
  fi
fi

if grep -q '^config\.yaml$' .gitignore 2>/dev/null; then
  ok "config.yaml is gitignored"
else
  bad "config.yaml is NOT gitignored"
  FAILURES+=("gitignore")
fi

if grep -rn "CHANGE-ME" config.yaml 2>/dev/null | grep -q .; then
  bad "config.yaml still contains sample placeholder secrets"
  note "run 'make secrets' and paste the values in"
  FAILURES+=("placeholder-secrets")
else
  ok "no placeholder secrets in config.yaml"
fi

# ---------------------------------------------------------------------------
printf '\n'
if [ ${#SKIPPED[@]} -gt 0 ]; then
  printf '\033[2mSkipped: %s\033[0m\n' "$(IFS=', '; echo "${SKIPPED[*]}")"
fi

if [ ${#FAILURES[@]} -eq 0 ]; then
  # "Clean" and "clean as far as it looked" are different claims, and the
  # difference is the whole value of the line. semgrep and pip-audit sat
  # uninstalled in a virtualenv for three days while this printed the first
  # one; nothing was wrong except that nothing was being checked.
  if [ ${#SKIPPED[@]} -gt 0 ]; then
    printf '\033[1;93m✓ Security scan clean — but %d of the tools did not run.\033[0m\n' \
      "${#SKIPPED[@]}"
    printf '\033[2m  A green run here only means as much as the list above allows.\033[0m\n'
    printf '\033[2m  make install-dev installs semgrep, pip-audit and gitleaks.\033[0m\n\n'
  else
    printf '\033[1;92m✓ Security scan clean — every tool ran.\033[0m\n\n'
  fi
  exit 0
fi

printf '\033[1;91m✗ Security scan failed: %s\033[0m\n' "$(IFS=', '; echo "${FAILURES[*]}")"
printf '  Reports in %s\n\n' "${REPORTS#"$REPO_ROOT"/}"
exit 1
