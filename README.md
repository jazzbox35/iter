# Iter Docker startup

## Clone and build

```bash
git clone --branch artemis-bot --single-branch https://github.com/jazzbox35/iter.git
cd iter
docker build -t iter .
```

## Run one container per bot

Run as many bots as desired by repeating the `docker run` command with a separate container for each bot.

Replace the placeholders with your OpenRouter API key, each bot's Slack bot token, and the Slack channel ID it should monitor. Invite each bot to its configured channel. The bots can share an OpenRouter key and a Slack channel. Use a different container name, Slack bot token, and Chroma volume for each bot.

### Artemis

```bash
docker run -d --init --name artemis \
  -e AI_API_KEY=YOUR_OPENROUTER_KEY \
  -e SLACK_BOT_TOKEN=ARTEMIS_SLACK_BOT_TOKEN \
  -e SLACK_CHANNEL_ID=ARTEMIS_SLACK_CHANNEL_ID \
  -v artemis-chroma:/PeTTa/chroma_db \
  iter
```

### Second bot

```bash
docker run -d --init --name second-bot \
  -e AI_API_KEY=YOUR_OPENROUTER_KEY \
  -e SLACK_BOT_TOKEN=SECOND_BOT_SLACK_BOT_TOKEN \
  -e SLACK_CHANNEL_ID=SECOND_BOT_SLACK_CHANNEL_ID \
  -v second-bot-chroma:/PeTTa/chroma_db \
  iter
```

To keep key and token values out of shell history, load them into your shell environment and pass `-e AI_API_KEY -e SLACK_BOT_TOKEN` without inline values.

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
