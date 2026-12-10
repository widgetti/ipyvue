#!/usr/bin/env bash
# Wait until a job of this workflow run has finished, and fail if it did not succeed.
# Usage: wait-for-job.sh <job name>, with GH_TOKEN set (actions: read).
set -u
job=$1
for _ in $(seq 300); do
  # empty while the job runs, or when the API call fails: then try again
  conclusion=$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID/jobs" \
    --jq ".jobs[] | select(.name == \"$job\") | .conclusion // empty")
  case "$conclusion" in
    success) exit 0 ;;
    "") sleep 2 ;;
    *) echo "The $job job ended with: $conclusion"; exit 1 ;;
  esac
done
echo "The $job job did not finish within 10 minutes"
exit 1
