DESCRIPTION="Set up and debug GitHub SSH auth (known_hosts + config) and fix libcrypto key-load errors caused by key-type/name mismatch."

# GitHub SSH setup & fix (cold-start, non-interactive)

These are the exact steps to make GitHub SSH auth work from a fresh reboot with no prior `~/.ssh` state.

## Preconditions
- `GITHUB_SSH_KEY` contains the full OpenSSH private key text (do **not** print it).
- When set, `GITHUB_REPO_URL` identifies the only GitHub repository associated with `GITHUB_SSH_KEY` for this workflow. Use it only to extract `OWNER/REPO`. Authentication uses `GITHUB_SSH_KEY` over SSH.

## 1) Create `~/.ssh` with correct permissions
```sh
mkdir -p ~/.ssh
chmod 700 ~/.ssh
```

## 2) Install the private key (do NOT assume ed25519)
Write the key to a neutral filename (avoids key-type/filename confusion):
```sh
printf "%s" "$GITHUB_SSH_KEY" > ~/.ssh/id_github
# ensure trailing newline
printf "\n" >> ~/.ssh/id_github
chmod 600 ~/.ssh/id_github
```

Optional sanity check (does not reveal the private key):
```sh
ssh-keygen -l -f ~/.ssh/id_github
```

### If you see `error in libcrypto`
Symptom:
- `Load key "...": error in libcrypto`

What fixed it here:
- The injected key was **ECDSA (nistp384)**. When I mistakenly saved it as `id_ed25519`, OpenSSH failed to load it.

Robust fix:
- Keep the neutral filename `id_github` and explicitly point SSH to it via `~/.ssh/config` (next step).

## 3) Pin GitHub host keys (avoid interactive prompt)
```sh
ssh-keyscan -t rsa,ecdsa,ed25519 github.com 2>/dev/null | sort -u > ~/.ssh/known_hosts
chmod 644 ~/.ssh/known_hosts
```

## 4) Force SSH to use the installed key
```sh
cat > ~/.ssh/config <<'CFG'
Host github.com
  HostName github.com
  User git
  IdentityFile ~/.ssh/id_github
  IdentitiesOnly yes
  StrictHostKeyChecking yes
  UserKnownHostsFile ~/.ssh/known_hosts
CFG
chmod 600 ~/.ssh/config
```

## 5) Test authentication (non-interactive)
```sh
ssh -o BatchMode=yes -T git@github.com
```
Expected output:
- `You've successfully authenticated, but GitHub does not provide shell access.`

Note: the exit code is often `1` even when auth succeeds (that’s normal for this GitHub message).
