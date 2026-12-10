#!/usr/bin/env bash
# Wait until a job of this workflow run has uploaded an artifact, and fail if the job
# fails. Usage: wait-for-artifact.sh <job name> <artifact name>, with GH_TOKEN set
# (actions: read). The step that runs this limits how long it waits (timeout-minutes).
set -u
job=$1
artifact=$2
run=repos/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID
while true; do
  # the job in the latest attempt of this run
  if ! state=$(gh api "$run/jobs" \
    --jq ".jobs[] | select(.name == \"$job\") | \"\(.conclusion // \"-\") \(.started_at // \"-\")\""); then
    # the API call failed (gh printed why): try again, less often
    sleep 10
    continue
  fi
  read -r conclusion started <<< "$state"
  case "${conclusion:--}" in
    success) exit 0 ;;
    -) ;;
    *) echo "The $job job ended with: $conclusion"; exit 1 ;;
  esac
  # The job still runs, but may have uploaded the artifact already. An artifact of an
  # earlier attempt of this run was made before the job started.
  if [[ ${started:--} != - ]] && count=$(gh api "$run/artifacts?name=$artifact" \
    --jq "[.artifacts[] | select(.created_at >= \"$started\")] | length") && ((count > 0)); then
    exit 0
  fi
  sleep 2
done
