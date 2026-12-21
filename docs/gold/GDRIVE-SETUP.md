# Google Drive shared folder + Pi MCP — setup

> **Partly superseded 2026-12-21.** The shared folder is now `IndCorp/Gold/Shakedown` (the human's
> own Drive, shared manually) and fills return by manual download + `24_submit_gold.py` — the MCP
> service-account read path is not in use. Keep this only if you later want the agent to read the
> folder directly.

Goal: one shared folder `munim-annotations` that (a) you drop the 5 dossiers into,
(b) Shivakumar CA uploads the completed `.fill.json` files into, and (c) the agent reads
directly through a Google Drive MCP server.

## What's already done

- Pi MCP config staged at `~/.pi/agent/mcp.json` — a `gdrive` server (service-account auth,
  read-only), set `enabled: false` until the key exists.
- Key directory created: `~/.config/munim/`.
- Vendor-facing instructions written: `docs/gold/VENDOR-HOWTO.html`.

## What you do (one-time, ~5 minutes)

### 1. Create the service account (Google Cloud)

1. Open <https://console.cloud.google.com/projectcreate> and create a project (e.g. `munim-drive`).
2. **Enable the Google Drive API**: APIs & Services → Enable APIs and services → search
   "Google Drive API" → Enable.
3. IAM & Admin → **Service Accounts** → **Create Service Account**.
   - Name: `munim-drive-reader`. Leave role grants empty → Done.

### 2. Download the key and put it where the config expects it

1. Open the service account → **Keys** tab → **Add Key** → **Create new key** → **JSON**.
   A `.json` file downloads.
2. Move/rename it to exactly:
   `~/.config/munim/gdrive-service-account.json`
   (i.e. `/home/ramshreyas/.config/munim/gdrive-service-account.json`).
3. Open that JSON and note the `client_email` — that is the service account's email address.

### 3. Create + share the folder

1. In Google Drive, create a folder named **`munim-annotations`**.
2. Right-click it → **Share**:
   - Add Shivakumar CA's Gmail → **Editor** (so they can upload).
   - Add the service account `client_email` → **Viewer** (read-only is enough — we only read).
3. Copy the **folder ID**: open the folder and read the URL —
   `https://drive.google.com/drive/folders/<FOLDER_ID>`.

### 4. Put the 5 dossiers in

Upload the 5 `*__shivakumar-ca.zip` files from `dossier/` into the folder.

### 5. Send me the folder ID

Message me the folder ID and confirm the key file is in place. I will then:
enable the server, run `pi mcp list` to confirm it connects, and test a list/read against the
folder.

## The vendor's side (already written)

Send the CA two things: the folder link, and `docs/gold/VENDOR-HOWTO.html`
(print to PDF or attach as-is — it opens in Chrome).

## Security notes

- The service account is scoped to **exactly one folder** with **Viewer** rights — it can read
  nothing else in your Drive.
- The key file is yours and must never be shared. It lives outside the git repo (in `~/.config/`).
- To revoke access later: remove the service account from the folder's Share list, or delete the
  key in Google Cloud (IAM → Service Accounts → Keys → delete).
