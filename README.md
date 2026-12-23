<div align="center">
  <img src="assets/logo.svg" width="88" height="88" alt="Tidegrid Antigravity Theme Logo" />
  <h1>Tidegrid — Antigravity Theme</h1>
  <p>
    <strong>Sumi Pond</strong> — Paired Zen charcoal-ink <strong>Dark</strong> &amp; Japanese washi-paper <strong>Light</strong> UI themes for <strong>Google Antigravity</strong>, featuring animated squared-grid ASCII koi &amp; tropical fish with hydrodynamic spine physics, schooling minnows, and diffusing water wakes.
  </p>
</div>

---

## Previews

### In Antigravity

| Dark Mode (`Sumi Pond · Dark`) | Light Mode (`Sumi Pond · Light`) |
| :---: | :---: |
| ![Tidegrid Dark Mode in Antigravity](previews/antigravity-dark.png) | ![Tidegrid Light Mode in Antigravity](previews/antigravity-light.png) |

### Animated Wallpapers

| Dark Pond (`12s Seamless Loop`) | Light Pond (`12s Seamless Loop`) |
| :---: | :---: |
| ![Tidegrid Dark Animated Pond](assets/tidegrid-dark-home.webp) | ![Tidegrid Light Animated Pond](assets/tidegrid-light-home.webp) |

---

## Features

- **Paired Dark & Light Modes:** Registers under one clean preset (`Tidegrid`) in both Dark (`#0E1013` charcoal sumi-ink + `#EE634E` vermilion koi-red) and Light (`#F6F7F9` washi paper + `#C93A2B` stamp vermilion).
- **WCAG AA Verified Contrast:** Every UI surface, primary button, link, status color, and Prism syntax token exceeds WCAG AA contrast thresholds (`>= 4.6:1`, body text `15.5:1–17:1`).
- **Animated Grid-Locked ASCII Fish (`.webp`):**
  - **18-Node Flexible Spine Physics:** Calm 12-second seamless loops with kick-and-glide speed modulation, elastic turn curvature, fluttering pectoral fins, and forked caudal tails strictly locked to an 8×8 squared ASCII grid.
  - **Real Fish Species:** **Goldfish**, **Kohaku Koi**, **Regal Blue Tang**, **Turquoise Reef Fish**, and **Calico Sanke Koi**.
  - **Reynolds Boids & 2D Water Wakes:** Schooling `-` / `~` minnows that part smoothly around larger fish, leaving Laplacian-diffusing pixel ripples behind every tail stroke.

---

## Installation

Clone this repository directly into your Antigravity global plugins directory:

### macOS / Linux
```bash
git clone https://github.com/PrinceMakhansa/tidegrid-antigravity-theme.git ~/.gemini/config/plugins/tidegrid-theme
```

### Windows (PowerShell)
```powershell
git clone https://github.com/PrinceMakhansa/tidegrid-antigravity-theme.git "$env:USERPROFILE\.gemini\config\plugins\tidegrid-theme"
```

### Apply the Theme
1. Open **Antigravity** (refresh or restart if it was already open).
2. Go to **Settings > Appearance > Preset** and select **Tidegrid** (or open **Customizations / Plugins > Tidegrid Theme** and click **Apply**).
3. Open **New chat** (Home) or any conversation to see the animated Home & Chat wallpapers.
   *(Tip: turn off **Strong contrast** under Settings > Appearance if you want the full edge-to-edge animated pond behind chat messages without a veil.)*

---

## Antigravity CLI (`agy`) Installation

Import the matching **Sumi Pond** native CLI color schemes (`cli/tidegrid-dark.json` and `cli/tidegrid-light.json`) directly from GitHub inside `agy`:

```text
/theme import https://github.com/PrinceMakhansa/tidegrid-antigravity-theme/blob/main/cli/tidegrid-dark.json
/theme import https://github.com/PrinceMakhansa/tidegrid-antigravity-theme/blob/main/cli/tidegrid-light.json
```

Then run `/theme` (or `/config` → **Color Scheme**) to pick **Tidegrid Dark**, **Tidegrid Light**, or **adaptive** (see `cli/settings-snippet.json`).

---

## Color Palette

| Token | Dark (`tidegrid-dark`) | Light (`tidegrid-light`) |
| :--- | :--- | :--- |
| `background` | `#0E1013` | `#F6F7F9` |
| `sidebar` | `#0A0B0E` | `#EDEFF2` |
| `card` | `#16191F` | `#FFFFFF` |
| `foreground` | `#EFF1F5` | `#191C21` |
| `primary` | `#EE634E` | `#C93A2B` |
| `primaryForeground` | `#140B09` | `#FFFDFC` |
| `codeForeground` | `#F29578` | `#B53528` |
| `link` | `#F27B68` | `#B83628` |
| `success` | `#6FD196` | `#267547` |
| `warning` | `#F0C062` | `#965E10` |
| `error` | `#F26B5E` | `#C4342D` |

---

## Customizing & Regenerating Wallpapers

Want to tweak fish species, colors, swimming speed, grid cell size, or water tints? The full procedural Python physics renderer is included at `scripts/generate_wallpapers.py`.

```bash
pip install pillow numpy
python scripts/generate_wallpapers.py
```

This regenerates all four seamless animated WebP wallpapers directly into `assets/` (`<= 4 MiB` each).

---

## License

Released under the [MIT License](LICENSE).
