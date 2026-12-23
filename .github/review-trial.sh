#!/usr/bin/env bash
# Runs one review attempt with the organization's guide, with or without the stop rule for large changes.
set -euo pipefail
export PATH="/opt/openhands/venv/bin:$PATH"
guide=.agents/skills/org-review-guide.md
mkdir -p "$(dirname "$guide")"
{
  printf '%s\n' '---' 'name: org-review-guide' 'description: Organization review rules for every pull request.' \
    'triggers:' '- /codereview' '---'
  awk 'seen >= 2; /^---$/ { seen++ }' ../.ai-llm-prompts/automation/openhands-review-guide.md
  if [ -n "$STOP_RULE" ]; then
    cat ../trial/.github/review-stop-rule.txt
  fi
} > "$guide"
PR_TITLE=$(gh pr view 18 --repo "$REPO_NAME" --json title --jq .title)
PR_BODY=$(gh pr view 18 --repo "$REPO_NAME" --json body --jq .body)
export PR_TITLE PR_BODY
SECONDS=0
rc=0
timeout --kill-after=30s 480s python /opt/openhands/extensions/plugins/pr-review/scripts/agent_script.py || rc=$?
echo "TRIAL RESULT exit $rc after $SECONDS s"
