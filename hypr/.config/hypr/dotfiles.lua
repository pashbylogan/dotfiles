-- Personal Quattro Hyprland overlay. The hypr.* module name is reloadable by
-- Omarchy's bootstrap, so these deltas reapply after every config reload.
-- [D-DELTA-STORAGE][F-HYPR-SEAM]

hl.config({
  input = {
    -- Replaces Omarchy's option string wholesale (kb_options is one scalar, not
    -- a merged list) while preserving its detected layout. Its Shift+Caps compose
    -- (omarchy:shift_caps_compose) is dropped on purpose — it only matters if
    -- Caps Lock stays Caps Lock. This also drops the grp:alts_toggle Omarchy
    -- appends for non-Latin or multiple layouts; harmless here (us), but it would
    -- cost the Left+Right Alt layout switch on such a machine. [D-CAPS-CTRL]
    kb_options = "ctrl:nocaps",
  },

  general = {
    -- Hyprland 0.56.2 defaults 5/20; Omarchy sets 5/10.
    gaps_in = 2,
    gaps_out = 4,
    -- The one deliberate restatement of an Omarchy default. This module loads
    -- after default.hypr.toggles, so window-no-gaps (which zeroes gaps, border
    -- and rounding) loses to every key we set. Omitting border_size would let
    -- that one through and leave the toggle half-applied: our gaps and rounding
    -- with no borders. [D-LOOKNFEEL][F-HYPR-SEAM]
    border_size = 2,
  },

  decoration = {
    rounding = 8,
    -- Quattro disables both effects, so `enabled` is the delta. Every other key
    -- here differs from Hyprland 0.56.2's own default; the ones that matched it
    -- (shadow render_power/color, blur size) are deliberately absent.
    shadow = {
      enabled = true,
      range = 2,
    },
    blur = {
      enabled = true,
      passes = 2,
      special = true,
      brightness = 0.72,
      contrast = 0.75,
    },
  },

  misc = {
    focus_on_activate = false,
  },
})

-- App placement remains a personal choice; unmatched rules are harmless when
-- an optional app is absent. [D-WORKSPACE-RULES]
o.window("(Alacritty|com.mitchellh.ghostty|kitty|foot)", { workspace = "1" })
o.window("brave-origin", { workspace = "2" })
o.window("(Slack|slack|obsidian)", { workspace = "3" })
o.window("jetbrains-idea", { workspace = "5" })
-- Spotify is the stock web app; its Brave --app window class carries the host.
o.window("^.+-open\\.spotify\\.com__.*$", { workspace = "10" })
-- Playwright's bundled Chromium is the only chromium-browser here (Brave is the
-- real browser); silent keeps a --headed run from dragging focus off workspace.
o.window("chromium-browser", { workspace = "9 silent" })

-- Float only Slack's huddle preview. Float is static, so match the initial
-- title explicitly. [D-SLACK-HUDDLE-FLOAT]
o.window(
  { class = "(Slack|slack)", initial_title = "^Slack - Huddle Preview$" },
  { float = true }
)

-- Quattro's terminal tag also covers org.omarchy.* and TUI.*. Match emulator
-- classes directly to preserve the narrower personal opacity choice.
-- [D-LOOKNFEEL]
o.window(
  "(Alacritty|kitty|com.mitchellh.ghostty|foot|org\\.codeberg\\.dnkl\\.foot|wezterm)",
  -- No `override`: it only stops the decoration:*_opacity globals multiplying in,
  -- and Quattro sets none of them (all three are Hyprland's default 1).
  { opacity = "0.86 0.78" }
)

-- Keep the personal HJKL mapping even where Quattro chose other actions.
-- [D-HJKL-DECLINED]
-- o.rebind clears whatever Omarchy binds on a chord first, so a stock bind can
-- never fire alongside ours. Omarchy's actions displaced so far: SUPER+J/K/L
-- toggle-split/keybindings/layout, SUPER+SPACE the root menu, SUPER+SHIFT+S
-- Maps, and SUPER+I input language (a no-op with one layout and no input
-- method). SUPER+ALT+SPACE (the Apps menu) stays free; leave SUPER+E free, as
-- the workspace-layout toggle conflicts with our overrides. SUPER+SHIFT+SPACE
-- hid the top bar whenever Shift caught the Apps menu chord; the bar stays on,
-- and Menu > Appearance > Menu Bar still hides it. [D-KEYBIND-OVERRIDES]
hl.unbind("SUPER + ALT + SPACE")
hl.unbind("SUPER + SHIFT + SPACE")
-- SUPER+L is reclaimed below; remove the other stock layout cycle shortcuts.
-- [D-KEYBIND-OVERRIDES]
hl.unbind("SUPER + ALT + L")
hl.unbind("XF86Display")

-- Menu and panel tables reach the shell through its global shortcuts, so a
-- keypress spawns nothing. [D-KEYBIND-OVERRIDES]
o.rebind("SUPER + D", "Omarchy menu", { menu = "root" })
o.rebind("SUPER + SPACE", "Apps menu", { menu = "apps" })
o.rebind("SUPER + I", "Show keybindings", { menu = "learn.keybindings" })

o.rebind("SUPER + H", "Focus on left window", hl.dsp.focus({ direction = "l" }))
o.rebind("SUPER + J", "Focus on below window", hl.dsp.focus({ direction = "d" }))
o.rebind("SUPER + K", "Focus on above window", hl.dsp.focus({ direction = "u" }))
o.rebind("SUPER + L", "Focus on right window", hl.dsp.focus({ direction = "r" }))

o.rebind("SUPER + SHIFT + H", "Swap window to the left", hl.dsp.window.swap({ direction = "l" }))
o.rebind("SUPER + SHIFT + J", "Swap window down", hl.dsp.window.swap({ direction = "d" }))
o.rebind("SUPER + SHIFT + K", "Swap window up", hl.dsp.window.swap({ direction = "u" }))
o.rebind("SUPER + SHIFT + L", "Swap window to the right", hl.dsp.window.swap({ direction = "r" }))

o.rebind(
  "SUPER + SHIFT + PERIOD",
  "Move workspace to next monitor",
  hl.dsp.workspace.move({ monitor = "+1" })
)

-- Fallback while the keyboard's PRINT key emits no Linux input event.
-- [D-SCREENSHOT-FALLBACK]
o.rebind("SUPER + SHIFT + S", "Screenshot", "omarchy-capture-screenshot")

-- Kinesis Calc sends F14 (evdev 184; X keycode 192). [D-KINESIS-REMAP]
o.rebind("code:192", "Clipboard history", { panel = "omarchy.clipboard" })
