#!/usr/bin/env bash
# Create the Task Factory VM on GCP. Usage: PROJECT=<id> bash scripts/gcp/create_vm.sh
# Costs: e2-standard-4 is roughly $0.13/h while RUNNING; the 50 GB disk is billed even when stopped.
# Stop when idle:  gcloud compute instances stop  taskfactory-vm --zone us-central1-a --project "$PROJECT"
# Start again:     gcloud compute instances start taskfactory-vm --zone us-central1-a --project "$PROJECT"
# Delete entirely: gcloud compute instances delete taskfactory-vm --zone us-central1-a --project "$PROJECT"
# SSH:  gcloud compute ssh tf@taskfactory-vm --zone us-central1-a --project "$PROJECT"
#       Always pass an explicit Linux user ("tf@"). gcloud otherwise uses the local OS username, and Ubuntu
#       rejects names that start with a digit (e.g. a numeric Windows employee ID), so SSH fails with
#       "Server refused our key". After the first login: sudo usermod -aG docker tf
set -euo pipefail
PROJECT="${PROJECT:?set PROJECT}"
ZONE="${ZONE:-us-central1-a}"
NAME="${NAME:-taskfactory-vm}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

gcloud services enable compute.googleapis.com --project "$PROJECT"
gcloud compute instances create "$NAME" --project "$PROJECT" --zone "$ZONE" \
  --machine-type e2-standard-4 \
  --image-family ubuntu-2404-lts-amd64 --image-project ubuntu-os-cloud \
  --boot-disk-size 50GB --boot-disk-type pd-balanced \
  --scopes cloud-platform \
  --labels purpose=innodata-hackathon,app=taskfactory \
  --metadata-from-file startup-script="$HERE/vm_startup.sh"
