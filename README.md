# 🎵 Highrise Music System

A two-component music streaming system: a **Node.js continuous audio streaming server** and a **Highrise Python bot** that controls it via REST API.

## Architecture

```
Highrise Chat → Python Bot → REST API → Node.js Server → yt-dlp → ffmpeg → /stream (MP3)
```

- Users type commands in Highrise chat (e.g., `!play lofi beats`)
- The Python bot parses commands and sends API requests to the Node.js server
- The server uses yt-dlp + ffmpeg to fetch and transcode audio
- A continuous MP3 stream is broadcast at `http://localhost:3000/stream`

---

## Prerequisites

Install these on your system:

| Tool | Installation |
|------|-------------|
| **Node.js** (v18+) | [nodejs.org](https://nodejs.org/) |
| **Python** (3.10+) | [python.org](https://www.python.org/) |
| **yt-dlp** | `pip install yt-dlp` |
| **ffmpeg** | [ffmpeg.org](https://ffmpeg.org/) or auto-bundled via `ffmpeg-static` |

---

## Quick Start

### 1. Start the Music Server

```bash
cd music-server
npm install
npm start
```

The server starts at `http://localhost:3000`. Test it:
- Open `http://localhost:3000` — see the API docs
- Open `http://localhost:3000/stream` in VLC or a browser — hear the stream

### 2. Configure the Highrise Bot

Edit `highrise-bot/.env`:
```env
HIGHRISE_ROOM_ID=your-room-id-here
HIGHRISE_API_TOKEN=your-api-token-here
MUSIC_SERVER_URL=http://localhost:3000
MUSIC_SERVER_API_KEY=your-secret-api-key-change-me
OWNER_USER_ID=your-highrise-user-id
```

### 3. Start the Bot

```bash
cd highrise-bot
pip install -r requirements.txt
python main.py
```

---

## Commands

### 🎶 Music (VIP+)
| Command | Aliases | Description |
|---------|---------|-------------|
| `!play <query/URL>` | `!p` | Play a song or add to queue |
| `!queue <query/URL>` | `!q` | Add a song to queue |
| `!shuffle` | — | Shuffle the queue |
| `!loop [off\|single\|queue]` | — | Toggle loop mode |

### ℹ️ Info (Everyone)
| Command | Aliases | Description |
|---------|---------|-------------|
| `!nowplaying` | `!np` | Show current song |
| `!playlist` | `!list` | Show the queue |
| `!search <query>` | — | Search YouTube |
| `!lyrics [song]` | — | Get lyrics |
| `!history` | — | Recently played |
| `!status` | — | Server status |
| `!help` | `!h` | Show commands |

### 🛡️ Admin
| Command | Aliases | Description |
|---------|---------|-------------|
| `!skip` | `!next`, `!s` | Skip current song |
| `!volume <0-100>` | `!vol`, `!v` | Set volume |
| `!remove <#>` | `!rm` | Remove from queue |
| `!clear` | — | Clear the queue |
| `!config` | `!settings` | View bot config |

### 👑 Owner Only
| Command | Description |
|---------|-------------|
| `!promote <user> <role>` | Promote a user |
| `!demote <user>` | Demote a user |
| `!prefix <new>` | Change command prefix |

---

## Role System

| Role | Level | Default Permissions |
|------|-------|-------------------|
| 👑 Owner | 4 | Everything |
| 🛡️ Admin | 3 | Skip, volume, remove, clear |
| ⭐ VIP | 2 | Play, queue, shuffle, loop |
| 👤 User | 1 | View only (np, playlist, lyrics, help) |

Roles are configured in `highrise-bot/config/permissions.json`. The owner is automatically set from the `OWNER_USER_ID` in `.env`.

---

## Configuration Files

| File | Purpose |
|------|---------|
| `music-server/.env` | Server port, bitrate, API key |
| `music-server/data/config.json` | Stream settings, queue limits, history size |
| `highrise-bot/.env` | Highrise credentials, server URL |
| `highrise-bot/config/bot_config.json` | Prefix, cooldowns, message templates |
| `highrise-bot/config/permissions.json` | Roles and command permissions |

---

## API Endpoints

The Node.js server exposes these REST endpoints:

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/stream` | No | Continuous MP3 stream |
| GET | `/api/status` | No | Server status |
| GET | `/api/nowplaying` | No | Current song |
| GET | `/api/queue` | No | Queue contents |
| GET | `/api/history` | No | Play history |
| POST | `/api/play` | Yes | Play a song |
| POST | `/api/queue` | Yes | Add to queue |
| POST | `/api/skip` | Yes | Skip song |
| POST | `/api/volume` | Yes | Set volume |
| POST | `/api/shuffle` | Yes | Shuffle queue |
| POST | `/api/loop` | Yes | Toggle loop |
| POST | `/api/clear` | Yes | Clear queue |
| DELETE | `/api/queue/:idx` | Yes | Remove from queue |
| GET | `/api/search?q=` | Yes | Search YouTube |
| GET | `/api/lyrics?q=` | Yes | Get lyrics |

Auth = `X-Api-Key` header matching `API_KEY` in `.env`.

---

## Troubleshooting

- **"Cannot connect to music server"** — Make sure the Node.js server is running first
- **"yt-dlp not found"** — Install with `pip install yt-dlp` and ensure it's on your PATH
- **No audio on stream** — Check that ffmpeg is installed (`ffmpeg -version`)
- **Bot not responding** — Verify your Room ID and API Token in `.env`
