# Iter Docker startup

Run a hive of Iter bots in separate Docker containers. Give the bots a shared GitHub collaboration repo so they can exchange work through commits and branches.

## Clone and build

```bash
git clone --branch artemis-bot --single-branch https://github.com/jazzbox35/iter.git
cd iter
docker build -t iter .
```

## Configure the shared collaboration repo

Use the same `GITHUB_REPO_URL` in each bot's `docker run` command to point the hive at the shared collaboration repo. Bots fetch updates from GitHub and push committed changes when asked.

`GITHUB_REPO_URL` identifies the collaboration repo. Iter reads its owner and repo name to construct an SSH remote. Set `GITHUB_SSH_KEY` to the contents of an SSH private key authorized for that repo and usable without an interactive passphrase prompt. Bots that push need write access.

### Create a GitHub deploy key

The following command creates a public and private key for the shared collaboration repo. Press Enter at both passphrase prompts so Iter can connect unattended.

```bash
ssh-keygen -t ecdsa -b 384 -C "your_email@example.com"
```

1. **Public key (`github_deploy_key.pub`).** On GitHub, open the shared collaboration repo and go to **Settings → Deploy keys → Add deploy key**. Paste the contents of the `.pub` file, give the key a title, and enable **Allow write access** if the bots will push. Then click **Add key**. [GitHub deploy key instructions](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys#deploy-keys)
2. **Private key **  Place in the "docker run" command.


## Run one container per bot

Repeat the `docker run` command for each bot. Use a different container name, Slack bot token, and Chroma volume for each one. Bots can share an OpenRouter API key and a Slack channel. Replace the placeholders and invite each bot to its configured channel.

### Artemis

```bash
docker run -d --init --name artemis \
  -e AI_API_KEY=YOUR_OPENROUTER_KEY \
  -e SLACK_BOT_TOKEN=ARTEMIS_SLACK_BOT_TOKEN \
  -e SLACK_CHANNEL_ID=ARTEMIS_SLACK_CHANNEL_ID \
  -e GITHUB_REPO_URL='https://github.com/OWNER/REPO' \
  -e GITHUB_SSH_KEY="..." \
  -v artemis-chroma:/PeTTa/chroma_db \
  iter
```

### Second bot

```bash
docker run -d --init --name second-bot \
  -e AI_API_KEY=YOUR_OPENROUTER_KEY \
  -e SLACK_BOT_TOKEN=SECOND_BOT_SLACK_BOT_TOKEN \
  -e SLACK_CHANNEL_ID=SECOND_BOT_SLACK_CHANNEL_ID \
  -e GITHUB_REPO_URL='https://github.com/OWNER/REPO' \
  -e GITHUB_SSH_KEY="..." \
  -v second-bot-chroma:/PeTTa/chroma_db \
  iter
```

## Check startup

```bash
docker logs -f artemis
# For the second bot
docker logs -f second-bot
```

## Stop and start existing containers

```bash
docker stop artemis
docker start artemis

docker stop second-bot
docker start second-bot
```

`docker start` reuses the container's environment variables and Chroma volume.

Note: keep an eye on your hive as these commands are only made for finite experiments, and security is not strict. 

## Three Iter bots with transcript recording

Build the chat image after updating the server and prepare the empty
transcript file beside `compose.yaml`.

```bash
docker build -t iterbots-chat ~/semantic-collapse-replication/create_iterbots_chat
touch transcript.txt
```

Place `cecily-custom-prompt.txt`, `dave-custom-prompt.txt` and
`artemis-custom-prompt.txt` beside `compose.yaml`.
Set `AI_API_KEY`, `SLACK_BOT_TOKEN` and `SLACK_CHANNEL_ID` in `.env`.
The referee uses `OPENROUTER_API_KEY`, falling back to `AI_API_KEY` if unset.
Each forwarded message may incur OpenRouter charges.

Run `docker compose up --build -d`. Cecily, Dave and Artemis forward successful
outgoing Slack posts to `http://iterbots-chat:8080/messages` on the project’s
`backend` bridge network.

The server saves committed messages to `./transcript.txt` at the end of
the last round or on a graceful shutdown (`docker compose down`). It keeps
messages in memory until then. Before the next run, archive the nonempty
file and run `touch transcript.txt` again. The server refuses to overwrite
an existing transcript.
