#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  bash scripts/vast.sh offers <disk-gb> <min-vram-gb>
  bash scripts/vast.sh instances
  bash scripts/vast.sh ssh-url <instance-id>
  bash scripts/vast.sh check <ssh-alias>
  bash scripts/vast.sh stage <ssh-alias> <run-id> [git-ref]
  bash scripts/vast.sh fetch <ssh-alias> <run-id> <new-local-dir>
EOF
}

fail() { printf '%s\n' "$*" >&2; exit 1; }
check_name() { [[ "$1" =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]] || fail "Invalid SSH alias or run ID: $1"; }
check_number() { [[ "$1" =~ ^[1-9][0-9]*$ ]] || fail "Expected a positive integer: $1"; }

action="${1:-help}"
case "$action" in
  offers)
    [[ $# = 3 ]] || fail 'Use offers <disk-gb> <min-vram-gb>'
    check_number "$2"; check_number "$3"
    vastai search offers "num_gpus=1 disk_space>=$2 gpu_ram>=$3 cuda_vers>=12.8" \
      --type=on-demand --storage "$2" --limit 10
    ;;
  instances)
    [[ $# = 1 ]] || fail 'Use instances'
    vastai show instances
    ;;
  ssh-url)
    [[ $# = 2 ]] || fail 'Use ssh-url <instance-id>'
    check_number "$2"
    vastai ssh-url "$2"
    ;;
  check)
    [[ $# = 2 ]] || fail 'Use check <ssh-alias>'
    check_name "$2"
    ssh -o BatchMode=yes "$2" 'uname -m && nvidia-smi && uv --version && df -h .'
    ;;
  stage)
    [[ $# = 3 || $# = 4 ]] || fail 'Use stage <ssh-alias> <run-id> [git-ref]'
    check_name "$2"; check_name "$3"
    [[ -z "$(git status --porcelain)" ]] || fail 'Commit the source before staging a remote run'
    commit=$(git rev-parse --verify --end-of-options "${4:-HEAD}^{commit}")
    temp=$(mktemp -d)
    trap 'rm -rf -- "$temp"' EXIT
    git archive --format=tar --output="$temp/source.tar" "$commit" pyproject.toml uv.lock .python-version configs src
    checksum=$(shasum -a 256 "$temp/source.tar" | cut -d ' ' -f 1)
    remote="kaggle-runs/$3"
    ssh -o BatchMode=yes "$2" "mkdir -p kaggle-runs && mkdir $remote && mkdir $remote/source"
    scp -q -o BatchMode=yes "$temp/source.tar" "$2:$remote/source.tar"
    ssh -o BatchMode=yes "$2" "cd $remote && printf '%s  source.tar\n' $checksum | sha256sum -c - && tar -xf source.tar -C source && printf '%s\n' $commit > commit.txt"
    printf 'Staged %s at %s:%s/source\n' "$commit" "$2" "$remote"
    ;;
  fetch)
    [[ $# = 4 ]] || fail 'Use fetch <ssh-alias> <run-id> <new-local-dir>'
    check_name "$2"; check_name "$3"
    destination="${4/#\~/$HOME}"
    case "$destination" in /*) ;; *) destination="$PWD/$destination" ;; esac
    mkdir -p -- "$(dirname -- "$destination")"
    mkdir -- "$destination"
    temp=$(mktemp -d "$destination/.download.XXXXXX")
    trap 'rm -rf -- "$temp"' EXIT
    remote="kaggle-runs/$3"
    scp -q -o BatchMode=yes "$2:$remote/artifacts.tar" "$2:$remote/artifacts.sha256" "$temp/"
    read -r expected extra < "$temp/artifacts.sha256"
    [[ "$expected" =~ ^[0-9a-f]{64}$ && -z "$extra" ]] || fail 'Invalid artifact checksum'
    actual=$(shasum -a 256 "$temp/artifacts.tar" | cut -d ' ' -f 1)
    [[ "$expected" == "$actual" ]] || fail 'Artifact checksum mismatch'
    mv -- "$temp/artifacts.tar" "$destination/artifacts.tar"
    mv -- "$temp/artifacts.sha256" "$destination/artifacts.sha256"
    printf 'Verified %s\n' "$destination/artifacts.tar"
    ;;
  help|-h|--help) usage ;;
  *) usage >&2; exit 2 ;;
esac
