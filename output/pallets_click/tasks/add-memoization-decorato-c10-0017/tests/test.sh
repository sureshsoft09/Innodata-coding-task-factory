#!/usr/bin/env bash
# Harbor 0.25.x verifier for add-memoization-decorato-c10-0017:
#   - installs hidden feature tests
#   - verifies pass_to_pass (regression + guard tests); any failure -> reward 0.0
#   - runs fail_to_pass (feature tests); reward = passing_feature / total_feature (1.0 if all pass)
#   - writes numeric reward to /logs/verifier/reward.txt (never crashes to null on ImportError)
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$SCRIPT_DIR/verify.py"
