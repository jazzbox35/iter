DESCRIPTION="Clone the intended GitHub repository over SSH and verify the shared checkout before fetching or pushing." 

# Repo workflow: clone + push over SSH (cold-start safe)

Use `~/Github_shared_repo` as the local checkout.

## 1) Identify and clone the repository

When `GITHUB_REPO_URL` has a value, it identifies the only repository associated with `GITHUB_SSH_KEY` for this workflow. Extract its exact GitHub `OWNER/REPO`. A GitHub HTTPS link is valid as a reference. Report an invalid reference or a conflicting request and stop. If the variable is unset or empty, use the repository explicitly identified by the user, or ask for it.

Set `REPO_SLUG` to that `OWNER/REPO` with any trailing `.git` removed. If the checkout path is absent, clone over SSH using the credentials from the setup guide.

```sh
REPO_SLUG='OWNER/REPO'
SSH_REMOTE="git@github.com:$REPO_SLUG.git"
GIT_SSH_COMMAND='ssh -o BatchMode=yes' git clone -- "$SSH_REMOTE" "$HOME/Github_shared_repo"
```

## 2) Verify the checkout before using it

Check both effective URLs using `git -C` so that each command targets the shared checkout regardless of the current directory:

```sh
git -C "$HOME/Github_shared_repo" remote get-url --all origin
git -C "$HOME/Github_shared_repo" remote get-url --push --all origin
```

Require exactly one fetch URL and one push URL, both GitHub SSH URLs for the intended `OWNER/REPO`. Stop and report a mismatch before fetching or pushing. Keep existing remotes intact and leave bundled dependencies such as Omega alone.

## 3) Verify fetch works over SSH (non-interactive)
```sh
GIT_SSH_COMMAND='ssh -o BatchMode=yes' git -C "$HOME/Github_shared_repo" fetch origin
```

## 4) Verify push permission (safe, no side effects)
```sh
BR="ssh-perm-test-$(date +%Y%m%d%H%M%S)"
GIT_SSH_COMMAND='ssh -o BatchMode=yes' git -C "$HOME/Github_shared_repo" push --dry-run origin HEAD:refs/heads/$BR
```
Exit code `0` means you have push permissions.

## 5) Example: README change + push
```sh
git -C "$HOME/Github_shared_repo" checkout -b iter-readme-hello-success
printf "\nHello Success from Iter!\n" >> "$HOME/Github_shared_repo/README.md"

git -C "$HOME/Github_shared_repo" add README.md
git -C "$HOME/Github_shared_repo" commit -m "Add Hello Success from Iter to README"
GIT_SSH_COMMAND='ssh -o BatchMode=yes' git -C "$HOME/Github_shared_repo" push -u origin iter-readme-hello-success
```

## 6) Optional: fast-forward merge to `main` and push
Only do this if you’re allowed to push to `main`:
```sh
git -C "$HOME/Github_shared_repo" fetch origin

git -C "$HOME/Github_shared_repo" checkout main
# keep local main identical to origin/main before merging

git -C "$HOME/Github_shared_repo" reset --hard origin/main

git -C "$HOME/Github_shared_repo" merge --ff-only iter-readme-hello-success
GIT_SSH_COMMAND='ssh -o BatchMode=yes' git -C "$HOME/Github_shared_repo" push origin main
```
