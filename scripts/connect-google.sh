#!/usr/bin/env bash
# Run in Google Cloud Shell as a project administrator. Safe to rerun.
set -euo pipefail
project=coolcode-data
sa=github-actions@coolcode-data.iam.gserviceaccount.com
repo=1463844081
pool=coolcode-lastmile
provider=github-main
gc(){ gcloud --project="$project" "$@"; }
number=$(gc projects describe "$project" --format='value(projectNumber)')
[[ $number =~ ^[0-9]+$ ]] || exit 1
gc services enable iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com bigquery.googleapis.com
[[ $(gc iam service-accounts describe "$sa" --format='value(uniqueId)') == 114483875622274485068 ]] || { echo "Unexpected service account. Stopping."; exit 1; }
pools(){ gc iam workload-identity-pools "$@" --location=global; }
providers(){ pools providers "$@" --workload-identity-pool="$pool"; }
base="projects/$number/locations/global/workloadIdentityPools/$pool"
name="$base/providers/$provider"
issuer=https://token.actions.githubusercontent.com
condition="assertion.repository_owner_id=='911357' && assertion.repository_id=='$repo' && assertion.ref=='refs/heads/main' && assertion.workflow_ref=='jsdyer/lastmilepercentile/.github/workflows/nightly.yml@refs/heads/main' && (assertion.event_name=='workflow_dispatch' || assertion.event_name=='schedule')"
if ! pools describe "$pool" >/dev/null 2>&1; then
  pools create "$pool" --display-name="CoolCode Last Mile only"
fi
others=$(providers list --format='value(name)')
[[ -z "$others" || "$others" == "$name" ]] || { echo "This pool has another provider. Stopping."; exit 1; }
if [[ -z "$others" ]]; then
  providers create-oidc "$provider" --issuer-uri="$issuer" --attribute-mapping="google.subject=assertion.repository_id" --attribute-condition="$condition"
fi
providers describe "$provider" --format=json | python3 -c '
import sys,json
p=json.load(sys.stdin)
if not (p["name"]==sys.argv[1] and p["oidc"]["issuerUri"]==sys.argv[2] and not p["oidc"].get("allowedAudiences") and p["attributeCondition"]==sys.argv[3] and p["attributeMapping"]=={"google.subject":"assertion.repository_id"} and not p.get("disabled") and p["state"]=="ACTIVE"):
    sys.exit("Provider configuration differs. No permissions granted.")' "$name" "$issuer" "$condition"
gc projects add-iam-policy-binding "$project" --member="serviceAccount:$sa" --role=roles/bigquery.jobUser --condition=None --quiet >/dev/null
gc iam service-accounts add-iam-policy-binding "$sa" --member="principal://iam.googleapis.com/$base/subject/$repo" --role=roles/iam.workloadIdentityUser --condition=None --quiet >/dev/null
printf '\nSetup complete. Copy only this public provider name back to CoolCode setup.\n%s\n' "$name"
