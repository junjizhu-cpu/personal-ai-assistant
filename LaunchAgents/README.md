# LaunchAgents: Optional macOS SeaTalk Scheduling

These files are macOS examples for scheduling the optional SeaTalk module. They are not required for the generic Gmail/calendar MVP.

Before installing, copy each plist to a private local file and replace placeholders such as:

- `/ABSOLUTE/PATH/TO/THIS/REPO`
- `/ABSOLUTE/PATH/TO/use-seatalk`
- `/usr/bin/python3` if your Python lives elsewhere

Do not commit user-specific installed plist files back to the repo.

## Prerequisites

1. SeaTalk Desktop can be read locally through your configured CDP reader.
2. Python dependencies are installed for the user running the LaunchAgent.
3. Required secrets and paths are available in your shell environment or private dotenv file.

Example private environment values:

```bash
COMPASS_API_KEY=your_compass_key
COMPASS_BASE_URL=https://compass.llm.shopee.io/compass-api/v1
UPSTASH_REDIS_REST_URL=https://...
UPSTASH_REDIS_REST_TOKEN=...
SEATALK_SKILL_ROOT=/ABSOLUTE/PATH/TO/use-seatalk
SEATALK_USER_HANDLE=@your.handle
SEATALK_WATCH_GROUPS=group-id-1,group-id-2
SEATALK_WATCH_KEYWORDS=Project A,Project B
SEATALK_VIP_CONTACTS=manager@example.com
```

## Install

```bash
REPO="/ABSOLUTE/PATH/TO/THIS/REPO"

cp "$REPO/LaunchAgents/com.goog-assistant.seatalk-snapshot.plist" ~/Library/LaunchAgents/
cp "$REPO/LaunchAgents/com.goog-assistant.seatalk-summary.plist" ~/Library/LaunchAgents/

# Edit both copied plist files in ~/Library/LaunchAgents/ before loading.
launchctl load ~/Library/LaunchAgents/com.goog-assistant.seatalk-snapshot.plist
launchctl load ~/Library/LaunchAgents/com.goog-assistant.seatalk-summary.plist
```

## Verify

```bash
launchctl list | grep goog-assistant
```

## Manual Test

```bash
python3 "$REPO/scripts/seatalk_snapshot.py" --hours 1
python3 "$REPO/scripts/seatalk_summary.py" --hours 1
```

## Logs

| File | Contents |
|---|---|
| `/tmp/goog-assistant-seatalk-snapshot.log` | Snapshot stdout |
| `/tmp/goog-assistant-seatalk-snapshot.err` | Snapshot errors |
| `/tmp/goog-assistant-seatalk-summary.log` | Summary stdout |
| `/tmp/goog-assistant-seatalk-summary.err` | Summary errors |

## Uninstall

```bash
launchctl unload ~/Library/LaunchAgents/com.goog-assistant.seatalk-snapshot.plist
launchctl unload ~/Library/LaunchAgents/com.goog-assistant.seatalk-summary.plist
rm ~/Library/LaunchAgents/com.goog-assistant.seatalk-*.plist
```

## Windows Note

LaunchAgents are macOS-only. On Windows, use Task Scheduler with equivalent commands and private environment variables.
