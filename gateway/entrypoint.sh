#!/bin/sh
# Starts LiteLLM and, once it answers, reconciles the virtual keys from keys.yaml.
set -eu

litellm --config /gateway/config.yaml --port 4000 &
litellm_pid=$!
trap 'kill -TERM "$litellm_pid" 2>/dev/null' TERM INT

if ! python /gateway/bootstrap_keys.py; then
  kill -TERM "$litellm_pid" 2>/dev/null
  exit 1
fi

wait "$litellm_pid"
