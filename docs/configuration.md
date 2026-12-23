# Configuration

Fly Notes works out of the box. To customize it, create a `config.json` in the
[data folder](../README.md#where-your-data-lives) containing **only the keys you want to change**.
Everything else keeps its default.

Example: a blue accent (focus ring and links) and a larger default window.

```json
{
  "colors": {
    "border_focus": "#1F5FAD",
    "link_color": "#1F5FAD"
  },
  "settings": {
    "default_width": 360,
    "default_height": 520
  }
}
```

| Section | What it controls | Examples of keys |
|---|---|---|
| `colors` | Every color in the UI | `header_bg`, `content_bg`, `border_focus`, `link_color` |
| `transparency` | Window opacity, `0.0`–`1.0` | `active` (focused, default `1.0`), `inactive` (default `0.75`) |
| `settings` | Sizes and behavior | `theme`, `default_width`, `always_on_top`, `max_visible_tasks`, `undo_timeout_ms`, `group_completed`, `checkbox_round`, `tasks_file` |
| `spacing` | Paddings and gaps | `sm`, `md`, `lg` |
| `fonts` | `[family, size, style…]` per text role (Segoe UI Variable, or Segoe UI where it is not installed) | `body`, `header`, `section` |
| `shortcuts` | Window-wide key bindings (Tk syntax) | `new_task`, `undo`, `toggle_always_on_top`, `close` |
| `strings` | Every UI text, for rewording or translating | `entry_placeholder`, `empty_state`, `undo_action` |

The full list of keys and their defaults is `DEFAULT_CONFIG` in
[`fly_notes/config/defaults.py`](../fly_notes/config/defaults.py).

Texts show exactly as you write them, including the section titles: `section_pending`
(default `"To do ({count})"`) and `section_completed` (default `"Done ({count})"`) are not
put in capitals. `{count}` is the number of tasks in the section.

## Dark theme

Set `settings.theme` to `"dark"` to switch every color to the dark preset (`DARK_COLORS` in
[`fly_notes/config/themes.py`](../fly_notes/config/themes.py)). The default is `"light"`.

```json
{
  "settings": { "theme": "dark" }
}
```

Colors you set in `colors` still win over the preset, so you can change a few of them:

```json
{
  "settings": { "theme": "dark" },
  "colors": { "border_focus": "#7FB3E8", "link_color": "#7FB3E8" }
}
```

Both presets pass the same contrast checks. The theme is read at startup, so restart Fly Notes
after changing it.

If you give the header its own color with `header_bg`, set `text_on_header` (the title) and
`header_icon` (the pin, minimize and close buttons) to match: by default they are dark, for the
light header.

## Card borders

Task rows are flat: `item_border` has the same color as `item_bg`, so no border is drawn. Give
`item_border` its own color to put each task in a card, and optionally a different `item_bg`
and a larger corner radius:

```json
{
  "colors": { "item_bg": "#FFFCE6", "item_bg_completed": "#FFFCE6", "item_border": "#EEDF94" },
  "settings": { "border_radius": 6, "item_padding_y": 7 }
}
```

Set `settings.checkbox_round` to `false` for square checkboxes.

## Mistakes in config.json

A mistake can't break the app:

- Unknown keys are ignored, and a warning is logged.
- An invalid value is replaced with its default, and the rest of the file still applies. That
  includes a malformed color, a size or limit of `0`, `true` where a number is expected, a font
  size that is not a whole number, and a `theme` other than `"light"` or `"dark"` (the light
  colors are used then).
- Two values that contradict each other both go back to their defaults: `min_width` above
  `default_width` (or the same for heights), and an unfocused opacity above the focused one.
- A file that is not valid JSON, or that is not an object, is ignored, and every setting uses
  its default.
- After startup, a dialog lists the values that were not used.
- A shortcut Tk doesn't understand falls back to its default; the other settings still apply.
- A color pair with poor contrast (below the WCAG ratio) only logs a warning.
